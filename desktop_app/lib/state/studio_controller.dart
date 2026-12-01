import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import '../services/engine_bridge.dart';

class StudioController extends ChangeNotifier {
  final EnginePaths paths;
  late final EngineBridge bridge;

  StudioController({EnginePaths? customPaths})
      : paths = customPaths ?? EnginePaths.discover() {
    bridge = EngineBridge(paths);
  }

  // Navigation:
  // 0 = Autopilot Studio, 1 = Kaggle Cloud, 2 = Media Vault, 3 = Connections & Keys, 4 = Live Console
  int activeNav = 0;

  // Notice stream for SnackBars
  final StreamController<String> _noticeStream =
      StreamController<String>.broadcast();
  Stream<String> get notices => _noticeStream.stream;

  void _notifyUser(String msg) {
    if (!_noticeStream.isClosed) {
      _noticeStream.add(msg);
    }
  }

  // Runtime Readiness
  bool pythonChecking = true;
  bool pythonReady = false;
  String pythonStatusLabel = 'Checking...';
  bool get engineReady => paths.engineFound;

  // Credentials & Account Live Verification (Strictly Honest Until Verified)
  LocalCredentialsSnapshot localCreds = const LocalCredentialsSnapshot();
  bool ytChecking = false;
  bool ytVerified = false;
  Map<String, dynamic>? channelInfo;

  bool igChecking = false;
  bool igVerified = false;
  Map<String, dynamic>? instaInfo;

  bool isConnectingYouTube = false;
  bool isBuildingZip = false;

  // Process & Autopilot State
  Process? _botProcess;
  bool isRunning = false;
  bool isStopping = false;

  // Upload Targets
  bool uploadToYouTube = true;
  bool uploadToInstagram = false;

  // Source Selection
  int inputMode = 0; // 0 = AI Topic Search, 1 = Direct Stream URL
  final TextEditingController topicController =
      TextEditingController(text: 'Gaming Highlights');
  final TextEditingController urlController = TextEditingController();
  bool isSearchingTopic = false;
  Map<String, dynamic>? selectedStream;
  List<Map<String, dynamic>> topicSearchResults = [];

  // Engine Configuration (exact protocol strings preserved for engine/cli_worker.py)
  String selectedClipperEngine =
      'Auto Smart Viral AI (Built-in High Retention)';
  String selectedTemplate = 'Auto Smart (Facecam Split or Blur)';
  String selectedWindow = '10 Minutes (Recommended)';
  String selectedCooldown = '10 Minutes (Recommended)';
  String selectedPrivacy = 'Unlisted (Review First)';

  // Live Telemetry
  int activeCycle = 0;
  String activeWindow = '00:00:00 -> 00:10:00';
  double progressValue = 0.0;
  String statusText = 'Standby. Configure a topic or stream URL to begin.';
  int pipelineStep = 0; // 0..6
  int cooldownRemaining = 0;
  int cooldownTotal = 0;

  // Virality Telemetry (Neutral until real highlight detection runs)
  bool hasLiveViralDetection = false;
  double viralityScore = 0.0;
  String hookFormula = 'Ready to analyze';
  String previewTitle = 'Waiting for live highlight detection...';
  double audioEnergy = 0.0;

  // Clips & Logs
  final List<Map<String, dynamic>> clips = [];
  bool refreshingClips = false;
  String? uploadingClipId;

  final List<Map<String, String>> logs = [];
  final ScrollController logScrollController = ScrollController();
  bool autoScrollLogs = true;
  String logFilter = 'ALL';

  String? pendingOAuthUrl;
  String? ytLastError;
  String? igLastError;
  Process? _oauthProcess;

  bool _disposed = false;

  Future<void> init() async {
    appendLog('Workspace root: ${paths.projectDir}', 'INFO');
    appendLog(
      paths.engineFound
          ? 'Engine located: ${paths.engineDir}'
          : 'Engine missing: expected ${paths.cliWorkerPath}',
      paths.engineFound ? 'INFO' : 'WARN',
    );
    appendLog('Python candidate: ${paths.pythonExe}', 'INFO');

    await refreshLocalSnapshot(updateTopicIfDefault: true);
    await checkPythonRuntime();

    if (paths.engineFound && pythonReady) {
      unawaited(verifyYouTubeLive(quiet: true));
      unawaited(verifyInstagramLive(quiet: true));
      unawaited(refreshClips());
    }
  }

  @override
  void dispose() {
    _disposed = true;
    topicController.dispose();
    urlController.dispose();
    logScrollController.dispose();
    _noticeStream.close();
    if (_botProcess != null) {
      try {
        _botProcess!.stdin.writeln('stop');
      } catch (_) {}
    }
    super.dispose();
  }

  void _safeNotify() {
    if (!_disposed) notifyListeners();
  }

  void setActiveNav(int index) {
    if (activeNav == index) return;
    activeNav = index;
    _safeNotify();
  }

  void setInputMode(int mode) {
    inputMode = mode;
    _safeNotify();
  }

  void setUploadTargets({bool? yt, bool? ig}) {
    if (yt != null) uploadToYouTube = yt;
    if (ig != null) uploadToInstagram = ig;
    _safeNotify();
  }

  void updateConfig({
    String? engine,
    String? template,
    String? window,
    String? cooldown,
    String? privacy,
  }) {
    if (engine != null) selectedClipperEngine = engine;
    if (template != null) selectedTemplate = template;
    if (window != null) selectedWindow = window;
    if (cooldown != null) selectedCooldown = cooldown;
    if (privacy != null) selectedPrivacy = privacy;
    _safeNotify();
  }

  void selectStream(Map<String, dynamic>? stream) {
    selectedStream = stream;
    if (stream != null && (stream['url'] ?? '').toString().isNotEmpty) {
      urlController.text = stream['url'].toString();
    }
    _safeNotify();
  }

  void clearSelectedStream() {
    selectedStream = null;
    topicSearchResults.clear();
    _safeNotify();
  }

  void setLogFilter(String filter) {
    logFilter = filter;
    _safeNotify();
  }

  void setAutoScrollLogs(bool value) {
    autoScrollLogs = value;
    _safeNotify();
  }

  void clearLogs() {
    logs.clear();
    _safeNotify();
  }

  void appendLog(String message, [String level = 'INFO']) {
    final now = DateTime.now().toIso8601String().substring(11, 19);
    logs.add({
      'time': now,
      'level': level,
      'message': message,
    });
    if (logs.length > 2000) {
      logs.removeRange(0, logs.length - 2000);
    }
    _safeNotify();

    if (autoScrollLogs && logScrollController.hasClients) {
      Future.delayed(const Duration(milliseconds: 50), () {
        if (!_disposed && logScrollController.hasClients) {
          logScrollController.animateTo(
            logScrollController.position.maxScrollExtent,
            duration: const Duration(milliseconds: 140),
            curve: Curves.easeOut,
          );
        }
      });
    }
  }

  Future<void> checkPythonRuntime() async {
    pythonChecking = true;
    _safeNotify();
    final (ok, label) = await bridge.checkPythonRuntime();
    pythonChecking = false;
    pythonReady = ok;
    pythonStatusLabel = label;
    appendLog('Runtime check: $label', ok ? 'SUCCESS' : 'ERROR');
    _safeNotify();
  }

  Future<void> refreshLocalSnapshot({bool updateTopicIfDefault = false}) async {
    localCreds = await bridge.readLocalSnapshot();
    if (updateTopicIfDefault &&
        localCreds.defaultTopic.isNotEmpty &&
        topicController.text.trim() == 'Gaming Highlights') {
      topicController.text = localCreds.defaultTopic;
    }
    if (localCreds.hasInstagramJson && !igVerified) {
      // Enable IG target by default only if user configured IG credentials
      uploadToInstagram = true;
    }
    _safeNotify();
  }

  Future<void> verifyYouTubeLive({bool quiet = false}) async {
    if (!paths.engineFound || !pythonReady) return;
    ytChecking = true;
    _safeNotify();

    try {
      final res = await Process.run(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'check_auth'],
        workingDirectory: paths.projectDir,
      );
      bool verified = false;
      Map<String, dynamic>? ch;
      for (final line in LineSplitter.split(res.stdout.toString())) {
        final t = line.trim();
        if (t.startsWith('{') && t.endsWith('}')) {
          try {
            final data = jsonDecode(t);
            if (data['type'] == 'auth_result') {
              verified = data['connected'] == true;
              if (verified && data['channel'] is Map<String, dynamic>) {
                ch = Map<String, dynamic>.from(data['channel']);
              }
            }
          } catch (_) {}
        }
      }
      ytVerified = verified;
      channelInfo = verified ? ch : null;
      if (!quiet) {
        if (verified) {
          final title = ch?['title'] ?? 'Verified';
          appendLog('YouTube OAuth verified live: $title', 'SUCCESS');
          _notifyUser('YouTube connected: $title');
        } else {
          appendLog('YouTube verification: Not connected.', 'WARN');
          _notifyUser('YouTube is not connected yet.');
        }
      }
    } catch (e) {
      ytVerified = false;
      channelInfo = null;
      if (!quiet) {
        appendLog('YouTube verify error: $e', 'ERROR');
      }
    } finally {
      ytChecking = false;
      await refreshLocalSnapshot();
      _safeNotify();
    }
  }

  Future<void> verifyInstagramLive({bool quiet = false}) async {
    if (!paths.engineFound || !pythonReady) {
      if (!quiet) {
        final msg =
            'Python runtime or engine worker not ready ($pythonStatusLabel).';
        igLastError = msg;
        appendLog(msg, 'ERROR');
        _notifyUser(msg);
        _safeNotify();
      }
      return;
    }
    igChecking = true;
    igLastError = null;
    _safeNotify();

    try {
      final res = await Process.run(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'check_insta'],
        workingDirectory: paths.projectDir,
      );
      bool verified = false;
      bool gotInstaAuth = false;
      Map<String, dynamic>? acct;
      for (final line in LineSplitter.split(res.stdout.toString())) {
        final t = line.trim();
        if (t.startsWith('{') && t.endsWith('}')) {
          try {
            final data = jsonDecode(t);
            if (data['type'] == 'insta_auth') {
              gotInstaAuth = true;
              verified = data['connected'] == true;
              if (verified && data['account'] is Map<String, dynamic>) {
                acct = Map<String, dynamic>.from(data['account']);
                igLastError = null;
              } else if (!verified && data['error'] != null) {
                igLastError = data['error'].toString().trim();
              }
            }
          } catch (_) {}
        }
      }
      if (!gotInstaAuth && res.stderr.toString().trim().isNotEmpty) {
        igLastError = res.stderr.toString().trim();
        appendLog(igLastError!, 'RAW');
      }
      igVerified = verified;
      instaInfo = verified ? acct : null;
      if (!verified && (igLastError == null || igLastError!.isEmpty)) {
        igLastError = 'Instagram is not connected.';
      }
      if (!quiet) {
        if (verified) {
          igLastError = null;
          final handle = acct?['username'] ?? 'Connected';
          appendLog('Instagram verified live: @$handle', 'SUCCESS');
          _notifyUser('Instagram connected: @$handle');
        } else {
          final reason = igLastError ?? 'Instagram is not connected.';
          appendLog('Instagram verification failed: $reason', 'WARN');
          _notifyUser('Instagram error: $reason');
        }
      }
    } catch (e) {
      igVerified = false;
      instaInfo = null;
      igLastError = '$e';
      if (!quiet) {
        appendLog('Instagram verify error: $e', 'ERROR');
        _notifyUser('Instagram verify error: $e');
      }
    } finally {
      igChecking = false;
      await refreshLocalSnapshot();
      _safeNotify();
    }
  }

  Future<void> importClientSecrets() async {
    final picked = await bridge.pickWindowsFile(
      title: 'Select Google OAuth client_secrets.json',
      filter: 'JSON Files (*.json)|*.json|All Files (*.*)|*.*',
    );
    if (picked == null) return;

    final result = await bridge.importClientSecrets(picked);
    appendLog(result.message, result.ok ? 'SUCCESS' : 'ERROR');
    _notifyUser(result.message);
    await refreshLocalSnapshot();
  }

  Future<void> connectYouTubeOAuth() async {
    if (isConnectingYouTube) return;
    if (!paths.engineFound || !pythonReady) {
      final msg = 'Python runtime or engine worker not ready ($pythonStatusLabel).';
      ytLastError = msg;
      appendLog(msg, 'ERROR');
      _notifyUser(msg);
      _safeNotify();
      return;
    }
    if (!localCreds.hasClientSecrets) {
      const msg = 'Import client_secrets.json first before connecting YouTube.';
      ytLastError = msg;
      _notifyUser(msg);
      _safeNotify();
      return;
    }

    isConnectingYouTube = true;
    pendingOAuthUrl = null;
    ytLastError = null;
    appendLog('Starting Google OAuth browser flow...', 'INFO');
    _notifyUser('Opening browser for Google OAuth consent...');
    _safeNotify();

    final stderrLines = <String>[];

    try {
      final proc = await Process.start(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'connect_youtube'],
        workingDirectory: paths.projectDir,
        environment: {'STREAMCLIPBOT_FLUTTER_OPENS_BROWSER': '1'},
      );
      _oauthProcess = proc;

      String? errorMsg;
      bool success = false;
      Map<String, dynamic>? ch;

      final stdoutFuture = proc.stdout
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .forEach((line) {
        final t = line.trim();
        if (t.startsWith('{') && t.endsWith('}')) {
          try {
            final data = jsonDecode(t);
            if (data['type'] == 'log') {
              appendLog(
                (data['message'] ?? '').toString(),
                (data['level'] ?? 'INFO').toString(),
              );
            } else if (data['type'] == 'oauth_url') {
              final url = (data['url'] ?? '').toString().trim();
              if (url.isNotEmpty) {
                pendingOAuthUrl = url;
                _safeNotify();
                appendLog('OAuth consent URL ready. Opening default browser...', 'INFO');
                unawaited(openUrlInBrowser(url).then((opened) {
                  if (!opened) {
                    appendLog(
                      'Browser did not open automatically. Click "Open Browser" or "Copy OAuth Link".',
                      'WARN',
                    );
                  }
                }));
              }
            } else if (data['type'] == 'connect_result') {
              success = data['success'] == true;
              if (success && data['channel'] is Map<String, dynamic>) {
                ch = Map<String, dynamic>.from(data['channel']);
              } else {
                errorMsg = data['error']?.toString();
              }
            }
          } catch (_) {}
        } else if (t.isNotEmpty) {
          appendLog(t, 'RAW');
        }
      });

      final stderrFuture = proc.stderr
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .forEach((err) {
        final trimmed = err.trim();
        if (trimmed.isNotEmpty) {
          stderrLines.add(trimmed);
          appendLog(trimmed, 'RAW');
        }
      });

      final results = await Future.wait<dynamic>([
        stdoutFuture,
        stderrFuture,
        proc.exitCode,
      ]);
      final exitCode = results[2] is int ? results[2] as int : 0;

      if (success) {
        await bridge.syncTokenToCredentials();
        ytVerified = true;
        ytLastError = null;
        channelInfo = ch;
        final title = ch?['title'] ?? 'YouTube Channel';
        appendLog('Connected YouTube channel: $title', 'SUCCESS');
        _notifyUser('Connected YouTube: $title');
      } else {
        final fallbackErr = stderrLines.isNotEmpty
            ? stderrLines.last
            : (exitCode != 0
                ? 'OAuth helper exited with code $exitCode.'
                : 'Google OAuth did not complete.');
        final msg = (errorMsg != null && errorMsg!.trim().isNotEmpty)
            ? errorMsg!.trim()
            : fallbackErr;
        ytLastError = msg;
        appendLog('YouTube OAuth failed: $msg', 'ERROR');
        _notifyUser('YouTube connection failed: $msg');
      }
    } catch (e) {
      ytLastError = '$e';
      appendLog('OAuth launch error: $e', 'ERROR');
      _notifyUser('OAuth launch error: $e');
    } finally {
      _oauthProcess = null;
      pendingOAuthUrl = null;
      isConnectingYouTube = false;
      await refreshLocalSnapshot();
      _safeNotify();
    }
  }

  Future<void> disconnectYouTube() async {
    final res = await bridge.clearYouTubeAuthFiles();
    if (res.ok) {
      ytVerified = false;
      ytLastError = null;
      pendingOAuthUrl = null;
      channelInfo = null;
    }
    appendLog(res.message, res.ok ? 'INFO' : 'ERROR');
    _notifyUser(res.message);
    await refreshLocalSnapshot();
  }

  Future<void> saveInstagramCredentials({
    required String igUserId,
    required String accessToken,
    required String username,
    required String name,
    required String pageId,
  }) async {
    final res = await bridge.saveInstagramCredentials(
      igUserId: igUserId,
      accessToken: accessToken,
      username: username,
      name: name,
      pageId: pageId,
    );
    appendLog(res.message, res.ok ? 'SUCCESS' : 'ERROR');
    _notifyUser(res.message);
    await refreshLocalSnapshot();
    if (res.ok) {
      await verifyInstagramLive(quiet: false);
    }
  }

  Future<void> importCookiesTxt() async {
    final picked = await bridge.pickWindowsFile(
      title: 'Select Netscape YouTube cookies.txt',
      filter: 'Text Files (*.txt)|*.txt|All Files (*.*)|*.*',
    );
    if (picked == null) return;

    final res = await bridge.importCookiesTxt(picked);
    appendLog(res.message, res.ok ? 'SUCCESS' : 'ERROR');
    _notifyUser(res.message);
    await refreshLocalSnapshot();
  }

  Future<void> saveBrandingConfig({
    required String brandHandle,
    required String defaultTopic,
    required String defaultHashtags,
  }) async {
    final res = await bridge.saveBrandingConfig(
      brandHandle: brandHandle,
      defaultTopic: defaultTopic,
      defaultHashtags: defaultHashtags,
    );
    appendLog(res.message, res.ok ? 'SUCCESS' : 'ERROR');
    _notifyUser(res.message);
    await refreshLocalSnapshot();
  }

  Future<void> buildCloudZip() async {
    if (isBuildingZip) return;
    if (!paths.engineFound || !pythonReady) {
      _notifyUser('Python runtime or engine directory is missing.');
      return;
    }
    isBuildingZip = true;
    _safeNotify();
    appendLog('Building Kaggle Cloud ZIP bundle...', 'INFO');

    try {
      final res = await bridge.buildCloudZip();
      appendLog(res.message, res.ok ? 'SUCCESS' : 'ERROR');
      _notifyUser(res.message);
    } finally {
      isBuildingZip = false;
      await refreshLocalSnapshot();
      _safeNotify();
    }
  }

  Future<void> refreshClips() async {
    if (!paths.engineFound || !pythonReady) return;
    refreshingClips = true;
    _safeNotify();

    try {
      final res = await Process.run(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'list_clips'],
        workingDirectory: paths.projectDir,
      );
      if (res.exitCode == 0) {
        for (final line in LineSplitter.split(res.stdout.toString())) {
          final t = line.trim();
          if (t.startsWith('{') && t.endsWith('}')) {
            final data = jsonDecode(t);
            if (data['type'] == 'clips_list') {
              final list =
                  List<Map<String, dynamic>>.from(data['clips'] ?? []);
              clips
                ..clear()
                ..addAll(list);
              break;
            }
          }
        }
      }
    } catch (e) {
      appendLog('Could not load clips library: $e', 'WARN');
    } finally {
      refreshingClips = false;
      _safeNotify();
    }
  }

  Future<void> searchTopic() async {
    final query = topicController.text.trim();
    if (query.isEmpty) {
      _notifyUser('Enter a topic to search.');
      return;
    }
    if (!paths.engineFound || !pythonReady) {
      _notifyUser('Engine or Python runtime is unavailable.');
      return;
    }

    isSearchingTopic = true;
    _safeNotify();
    appendLog('Searching top streams for topic: "$query"...', 'INFO');

    try {
      final res = await Process.run(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'search_topic', '--topic', query],
        workingDirectory: paths.projectDir,
      );

      if (res.exitCode == 0) {
        bool foundAny = false;
        for (final line in LineSplitter.split(res.stdout.toString())) {
          final t = line.trim();
          if (t.startsWith('{') && t.endsWith('}')) {
            final data = jsonDecode(t);
            if (data['type'] == 'topic_search_results') {
              if (data['success'] == true) {
                final vids =
                    List<Map<String, dynamic>>.from(data['videos'] ?? []);
                topicSearchResults = vids;
                if (vids.isNotEmpty) {
                  selectedStream = vids.first;
                  urlController.text = (vids.first['url'] ?? '').toString();
                  appendLog(
                    'Selected top stream: "${vids.first['title']}" (${vids.first['uploader']})',
                    'VIRAL',
                  );
                } else {
                  _notifyUser('No long-form streams found for "$query".');
                }
                foundAny = true;
              } else {
                appendLog(
                  'Search returned error: ${data['error']}',
                  'ERROR',
                );
                _notifyUser('Search failed: ${data['error']}');
              }
              break;
            }
          }
        }
        if (!foundAny && res.stderr.toString().trim().isNotEmpty) {
          appendLog(res.stderr.toString().trim(), 'WARN');
        }
      } else {
        appendLog('Topic search exited (${res.exitCode}).', 'ERROR');
      }
    } catch (e) {
      appendLog('Topic search error: $e', 'ERROR');
    } finally {
      isSearchingTopic = false;
      _safeNotify();
    }
  }

  Future<void> inspectDirectUrl() async {
    final url = urlController.text.trim();
    if (url.isEmpty) {
      _notifyUser('Paste a stream or video URL first.');
      return;
    }
    if (!paths.engineFound || !pythonReady) {
      _notifyUser('Engine or Python runtime is unavailable.');
      return;
    }

    isSearchingTopic = true;
    _safeNotify();
    appendLog('Inspecting stream URL: $url', 'INFO');

    try {
      final res = await Process.run(
        paths.pythonExe,
        [paths.cliWorkerPath, '--action', 'inspect', '--url', url],
        workingDirectory: paths.projectDir,
      );
      if (res.exitCode == 0) {
        for (final line in LineSplitter.split(res.stdout.toString())) {
          final t = line.trim();
          if (t.startsWith('{') && t.endsWith('}')) {
            final data = jsonDecode(t);
            if (data['type'] == 'inspect_result') {
              if (data['success'] == true &&
                  data['meta'] is Map<String, dynamic>) {
                selectedStream = Map<String, dynamic>.from(data['meta']);
                selectedStream!['url'] = url;
                appendLog(
                  'Inspect ready: "${selectedStream?['title']}" by ${selectedStream?['uploader']}',
                  'SUCCESS',
                );
              } else {
                appendLog('Inspect failed: ${data['error']}', 'ERROR');
                _notifyUser('Inspect failed: ${data['error']}');
              }
              break;
            }
          }
        }
      }
    } catch (e) {
      appendLog('Inspect error: $e', 'ERROR');
    } finally {
      isSearchingTopic = false;
      _safeNotify();
    }
  }

  int windowSecondsForLabel(String label) {
    if (label.contains('5')) return 300;
    if (label.contains('15')) return 900;
    if (label.contains('20')) return 1200;
    return 600;
  }

  int cooldownSecondsForLabel(String label) {
    if (label.contains('No Delay')) return 0;
    if (label.contains('5')) return 300;
    if (label.contains('15')) return 900;
    return 600;
  }

  String privacyCodeForLabel(String label) {
    if (label.contains('Public')) return 'public';
    if (label.contains('Private')) return 'private';
    return 'unlisted';
  }

  String engineKeyForLabel(String label) {
    if (label.contains('Clips Kitty')) return 'clips_kitty';
    if (label.contains('Whisper Energy')) return 'whisper_energy';
    return 'native';
  }

  Future<void> startAutopilot() async {
    if (isRunning) return;
    if (!paths.engineFound || !pythonReady) {
      _notifyUser('Python runtime or engine worker not available.');
      return;
    }
    if (!uploadToYouTube && !uploadToInstagram) {
      _notifyUser('Enable at least one upload target (YouTube or Instagram).');
      return;
    }

    final windowSec = windowSecondsForLabel(selectedWindow);
    final cooldownSec = cooldownSecondsForLabel(selectedCooldown);
    final privacy = privacyCodeForLabel(selectedPrivacy);
    final engineArg = engineKeyForLabel(selectedClipperEngine);

    final args = <String>[paths.cliWorkerPath];

    if (inputMode == 0) {
      final topic = topicController.text.trim();
      if (topic.isEmpty) {
        _notifyUser('Enter a topic before starting Autopilot.');
        return;
      }
      args.addAll([
        '--action',
        'auto_topic',
        '--topic',
        topic,
      ]);
    } else {
      final url = urlController.text.trim();
      if (url.isEmpty) {
        _notifyUser('Paste a stream URL before starting Autopilot.');
        return;
      }
      args.addAll([
        '--action',
        'loop',
        '--url',
        url,
      ]);
    }

    args.addAll([
      '--window',
      windowSec.toString(),
      '--cooldown',
      cooldownSec.toString(),
      '--template',
      selectedTemplate,
      '--privacy',
      privacy,
      '--autopilot',
      '--headless',
      '--engine',
      engineArg,
    ]);

    if (!uploadToYouTube) {
      args.add('--no-yt');
    }
    if (uploadToInstagram) {
      args.add('--insta');
    }

    isRunning = true;
    isStopping = false;
    progressValue = 0.05;
    pipelineStep = 1;
    cooldownRemaining = 0;
    statusText = 'Initializing Autopilot pipeline...';
    _safeNotify();

    final ytLabel = channelInfo?['custom_url']?.toString().isNotEmpty == true
        ? 'YouTube (${channelInfo!['custom_url']})'
        : 'YouTube Shorts';
    final igLabel = instaInfo?['username']?.toString().isNotEmpty == true
        ? 'Instagram (@${instaInfo!['username']})'
        : 'Instagram Reels';
    final targets = [
      if (uploadToYouTube) ytLabel,
      if (uploadToInstagram) igLabel,
    ].join(' + ');

    appendLog('Launching Autopilot -> [$targets]', 'INFO');
    appendLog('Clipper Engine: $selectedClipperEngine', 'INFO');

    try {
      _botProcess = await Process.start(
        paths.pythonExe,
        args,
        workingDirectory: paths.projectDir,
      );

      _botProcess!.stdout
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .listen(_handleWorkerStdoutLine);

      _botProcess!.stderr
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .listen((err) {
        if (err.trim().isNotEmpty) {
          appendLog(err.trim(), 'RAW');
        }
      });

      unawaited(_botProcess!.exitCode.then((code) {
        if (_disposed) return;
        isRunning = false;
        isStopping = false;
        pipelineStep = 0;
        cooldownRemaining = 0;
        statusText = 'Standby (Last run exit code: $code).';
        appendLog('Engine process exited with code $code.', 'INFO');
        _safeNotify();
      }));
    } catch (e) {
      isRunning = false;
      isStopping = false;
      pipelineStep = 0;
      statusText = 'Failed to launch engine: $e';
      appendLog('Process start error: $e', 'ERROR');
      _safeNotify();
    }
  }

  void stopAutopilot() {
    if (!isRunning || isStopping) return;
    isStopping = true;
    statusText = 'Stopping gracefully after active stage...';
    appendLog('Stop requested by user. Sending stop signal...', 'WARN');
    _safeNotify();

    try {
      _botProcess?.stdin.writeln('stop');
    } catch (_) {
      _botProcess?.kill();
    }
  }

  void _handleWorkerStdoutLine(String line) {
    final trimmed = line.trim();
    if (trimmed.isEmpty) return;

    if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
      try {
        final data = jsonDecode(trimmed);
        if (data is Map<String, dynamic>) {
          final type = data['type'];
          switch (type) {
            case 'log':
              appendLog(
                (data['message'] ?? '').toString(),
                (data['level'] ?? 'INFO').toString(),
              );
              return;
            case 'topic_selected':
              if (data['video'] is Map<String, dynamic>) {
                selectedStream = Map<String, dynamic>.from(data['video']);
                _safeNotify();
              }
              return;
            case 'cycle_start':
              activeCycle = (data['cycle'] as num?)?.toInt() ?? 1;
              activeWindow = (data['window'] ?? '').toString();
              statusText = 'Cycle #$activeCycle: Scanning audio window...';
              progressValue = 0.15;
              pipelineStep = 1;
              cooldownRemaining = 0;
              _safeNotify();
              return;
            case 'progress':
              final pct =
                  (data['pct'] as num?)?.toDouble() ?? progressValue;
              final st = data['status']?.toString() ?? statusText;
              int step = pipelineStep;
              if (pct >= 0.90) {
                step = 6;
              } else if (pct >= 0.82) {
                step = 5;
              } else if (pct >= 0.65) {
                step = 4;
              } else if (pct >= 0.45) {
                step = 3;
              } else if (pct >= 0.20) {
                step = 2;
              } else {
                step = 1;
              }
              progressValue = pct.clamp(0.0, 1.0);
              statusText = st;
              pipelineStep = step;
              _safeNotify();
              return;
            case 'viral_detected':
              hasLiveViralDetection = true;
              viralityScore =
                  (data['viral_score'] as num?)?.toDouble() ?? 85.0;
              hookFormula =
                  (data['hook_formula'] ?? 'High Retention Beat').toString();
              previewTitle = (data['title'] ?? previewTitle).toString();
              final rawScore = (data['score'] as num?)?.toDouble() ?? 7.5;
              audioEnergy = (rawScore * 10.0).clamp(20.0, 98.0);
              pipelineStep = 3;
              _safeNotify();
              return;
            case 'clip_ready':
              if (data['clip'] is Map<String, dynamic>) {
                final clip = Map<String, dynamic>.from(data['clip']);
                final id = clip['id'];
                final existingIdx = clips.indexWhere((c) => c['id'] == id);
                if (existingIdx >= 0) {
                  clips[existingIdx] = clip;
                } else {
                  clips.insert(0, clip);
                }
                progressValue = 1.0;
                appendLog('Clip saved: ${clip['title']}', 'SUCCESS');
                _safeNotify();
              }
              return;
            case 'youtube_uploaded':
              appendLog(
                'Uploaded to YouTube Shorts: ${data['url']}',
                'SUCCESS',
              );
              return;
            case 'instagram_uploaded':
              appendLog(
                'Uploaded to Instagram Reels: ${data['url']}',
                'SUCCESS',
              );
              return;
            case 'upload_limit_hit':
              final platform = data['platform'] ?? 'Platform';
              final reason = data['reason'] ?? 'Daily quota limit reached';
              appendLog(
                '$platform limit reached ($reason). Clip saved locally.',
                'WARN',
              );
              _notifyUser('$platform limit reached. Saved in Media Vault.');
              return;
            case 'cooldown':
              cooldownRemaining = (data['remaining'] as num?)?.toInt() ?? 0;
              cooldownTotal = (data['total'] as num?)?.toInt() ?? 1;
              pipelineStep = 0;
              statusText =
                  'Cooldown: ${cooldownRemaining}s until Cycle #${activeCycle + 1}...';
              _safeNotify();
              return;
            case 'bot_stopped':
              isRunning = false;
              isStopping = false;
              progressValue = 0.0;
              pipelineStep = 0;
              cooldownRemaining = 0;
              statusText = 'Autopilot stopped.';
              _safeNotify();
              return;
            case 'error':
              final msg = (data['message'] ?? 'Unknown engine error').toString();
              appendLog(msg, 'ERROR');
              _notifyUser(msg);
              return;
          }
        }
      } catch (_) {}
    }

    appendLog(trimmed, 'RAW');
  }

  Future<void> uploadClipDirect(String clipId, {String target = 'both'}) async {
    if (!paths.engineFound || !pythonReady) {
      _notifyUser('Python runtime or engine not ready.');
      return;
    }
    uploadingClipId = clipId;
    appendLog('Starting manual upload for $clipId (target: $target)...', 'UPLOAD');
    _notifyUser('Uploading clip...');
    _safeNotify();

    try {
      final res = await Process.run(
        paths.pythonExe,
        [
          paths.cliWorkerPath,
          '--action',
          'upload_clip',
          '--clip-id',
          clipId,
          '--target',
          target,
        ],
        workingDirectory: paths.projectDir,
      );
      for (final line in LineSplitter.split(res.stdout.toString())) {
        final t = line.trim();
        if (t.startsWith('{') && t.endsWith('}')) {
          try {
            final ev = jsonDecode(t);
            if (ev['type'] == 'log') {
              appendLog(
                (ev['message'] ?? '').toString(),
                (ev['level'] ?? 'INFO').toString(),
              );
            } else if (ev['type'] == 'youtube_uploaded') {
              appendLog('YouTube Short live: ${ev['url']}', 'SUCCESS');
            } else if (ev['type'] == 'instagram_uploaded') {
              appendLog('Instagram Reel live: ${ev['url']}', 'SUCCESS');
            }
          } catch (_) {}
        } else if (t.isNotEmpty) {
          appendLog(t, 'RAW');
        }
      }
      if (res.stderr.toString().trim().isNotEmpty) {
        appendLog(res.stderr.toString().trim(), 'RAW');
      }
      await refreshClips();
      _notifyUser('Upload finished. Check Media Vault status.');
    } catch (e) {
      appendLog('Upload error: $e', 'ERROR');
      _notifyUser('Upload error: $e');
    } finally {
      uploadingClipId = null;
      _safeNotify();
    }
  }

  void openOutputsFolder() {
    final dir = Directory(paths.outputsDir);
    if (!dir.existsSync()) {
      dir.createSync(recursive: true);
    }
    Process.run('explorer.exe', [dir.path]);
  }

  void openFileExplorer(String path) {
    Process.run('explorer.exe', ['/select,', path]);
  }

  void playVideo(String videoPath) {
    unawaited(_openWindowsTarget(videoPath));
  }

  Future<bool> openUrlInBrowser(String url) {
    return _openWindowsTarget(url);
  }

  Future<bool> _openWindowsTarget(String target) async {
    final trimmed = target.trim();
    if (trimmed.isEmpty) return false;
    final escaped = trimmed.replaceAll("'", "''");
    final psScript = "Start-Process -FilePath '$escaped'";
    final utf16Bytes = <int>[];
    for (final unit in psScript.codeUnits) {
      utf16Bytes.add(unit & 0xFF);
      utf16Bytes.add((unit >> 8) & 0xFF);
    }
    final encoded = base64Encode(utf16Bytes);
    try {
      final res = await Process.run(
        'powershell.exe',
        [
          '-NoProfile',
          '-NonInteractive',
          '-WindowStyle',
          'Hidden',
          '-EncodedCommand',
          encoded,
        ],
      );
      if (res.exitCode == 0) return true;
      final err = res.stderr.toString().trim();
      if (err.isNotEmpty) {
        appendLog('Browser launch error: $err', 'WARN');
      }
    } catch (e) {
      appendLog('Browser launch failed: $e', 'WARN');
    }
    return false;
  }

  Future<void> importInstagramCredentials() async {
    final picked = await bridge.pickWindowsFile(
      title: 'Select Instagram Graph API JSON (instagram_credentials.json)',
      filter: 'JSON Files (*.json)|*.json|All Files (*.*)|*.*',
    );
    if (picked == null) return;
    igLastError = null;
    final res = await bridge.importInstagramCredentials(picked);
    appendLog(res.message, res.ok ? 'SUCCESS' : 'ERROR');
    _notifyUser(res.message);
    await refreshLocalSnapshot();
    if (res.ok && paths.engineFound && pythonReady) {
      await verifyInstagramLive();
    }
  }

  void cancelYouTubeOAuth() {
    final proc = _oauthProcess;
    if (proc != null) {
      try {
        proc.kill();
      } catch (_) {}
      _oauthProcess = null;
    }
    pendingOAuthUrl = null;
    appendLog('Cancelled pending YouTube browser OAuth.', 'WARN');
    _safeNotify();
  }

  String formatViews(dynamic v) {
    if (v == null) return '0';
    final n = v is int ? v : int.tryParse(v.toString()) ?? 0;
    if (n >= 1000000) return '${(n / 1000000).toStringAsFixed(1)}M';
    if (n >= 1000) return '${(n / 1000).toStringAsFixed(1)}K';
    return n.toString();
  }
}
