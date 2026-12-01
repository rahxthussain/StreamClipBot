import 'dart:convert';
import 'dart:io';

/// Discovered workspace and runtime paths resolved dynamically relative to the executable.
class EnginePaths {
  final String projectDir;
  final String engineDir;
  final String credentialsDir;
  final String outputsDir;
  final String kaggleStudioDir;
  final String pythonExe;
  final bool engineFound;

  const EnginePaths({
    required this.projectDir,
    required this.engineDir,
    required this.credentialsDir,
    required this.outputsDir,
    required this.kaggleStudioDir,
    required this.pythonExe,
    required this.engineFound,
  });

  String get cliWorkerPath => _join(engineDir, 'cli_worker.py');
  String get tokenManagerPath => _join(kaggleStudioDir, 'token_manager.py');

  static String _join(String a, String b) {
    if (a.endsWith('\\') || a.endsWith('/')) return '$a$b';
    return '$a${Platform.pathSeparator}$b';
  }

  /// Resolves `engine/cli_worker.py` and Python interpreter portably with zero hardcoded user paths.
  static EnginePaths discover() {
    final sep = Platform.pathSeparator;
    final candidates = <String>[];

    void addAncestors(String startPath) {
      if (startPath.isEmpty) return;
      Directory dir = Directory(startPath);
      for (int i = 0; i < 6; i++) {
        final normalized = dir.path;
        if (!candidates.contains(normalized)) {
          candidates.add(normalized);
        }
        final parent = dir.parent;
        if (parent.path == dir.path) break;
        dir = parent;
      }
    }

    try {
      addAncestors(File(Platform.resolvedExecutable).parent.path);
    } catch (_) {}
    addAncestors(Directory.current.path);

    String foundProject = '';
    String foundEngine = '';

    for (final root in candidates) {
      final worker = File('$root${sep}engine${sep}cli_worker.py');
      if (worker.existsSync()) {
        foundProject = root;
        foundEngine = '$root${sep}engine';
        break;
      }
    }

    final engineFound = foundEngine.isNotEmpty;
    if (!engineFound) {
      String fallbackRoot = Directory.current.path;
      try {
        final exeParent = File(Platform.resolvedExecutable).parent;
        if (exeParent.path.toLowerCase().endsWith('${sep}app')) {
          fallbackRoot = exeParent.parent.path;
        }
      } catch (_) {}
      foundProject = fallbackRoot;
      foundEngine = '$fallbackRoot${sep}engine';
    }

    final candidatePythons = <String>[
      '$foundProject$sep.venv${sep}Scripts${sep}python.exe',
      '$foundProject${sep}venv${sep}Scripts${sep}python.exe',
      '${Directory(foundProject).parent.path}$sep.venv${sep}Scripts${sep}python.exe',
      '${Directory(foundProject).parent.path}${sep}venv${sep}Scripts${sep}python.exe',
      '$foundProject${sep}python${sep}python.exe',
      'python',
    ];

    String? fullEnginePython;
    String? authReadyPython;
    String? runnablePython;

    void probePython(String cmd, List<String> prefixArgs) {
      if (cmd != 'python' && cmd != 'py' && !File(cmd).existsSync()) {
        return;
      }
      try {
        final probe = Process.runSync(
          cmd,
          [
            ...prefixArgs,
            '-c',
            'import sys, importlib.util; '
                'auth = all(importlib.util.find_spec(m) is not None for m in ("requests","google_auth_oauthlib","googleapiclient")); '
                'clip = all(importlib.util.find_spec(m) is not None for m in ("cv2","yt_dlp")); '
                'print(sys.executable); print("FULL" if (auth and clip) else ("AUTH" if auth else "BARE"))',
          ],
          workingDirectory: foundProject,
        );
        if (probe.exitCode != 0) return;
        final lines = probe.stdout
            .toString()
            .split(RegExp(r'\r?\n'))
            .map((e) => e.trim())
            .where((e) => e.isNotEmpty)
            .toList();
        if (lines.length < 2) return;
        final exePath = lines.first;
        final tier = lines.last;
        runnablePython ??= exePath;
        if (tier == 'AUTH' || tier == 'FULL') {
          authReadyPython ??= exePath;
        }
        if (tier == 'FULL') {
          fullEnginePython ??= exePath;
        }
      } catch (_) {}
    }

    for (final py in candidatePythons) {
      probePython(py, const []);
      if (fullEnginePython != null) break;
    }
    if (fullEnginePython == null) {
      probePython('py', const ['-3']);
    }

    final resolvedPython =
        fullEnginePython ?? authReadyPython ?? runnablePython ?? 'python';

    return EnginePaths(
      projectDir: foundProject,
      engineDir: foundEngine,
      credentialsDir: '$foundProject${sep}credentials',
      outputsDir: '$foundProject${sep}outputs',
      kaggleStudioDir: '$foundProject${sep}kaggle_studio',
      pythonExe: resolvedPython,
      engineFound: engineFound,
    );
  }
}

class LocalCredentialsSnapshot {
  final bool hasClientSecrets;
  final String? clientSecretsPath;
  final bool hasTokenJson;
  final String? tokenJsonPath;
  final bool hasInstagramJson;
  final String igUserId;
  final String igAccessToken;
  final String igUsername;
  final String igName;
  final String igPageId;
  final String igAppId;
  final bool hasCookies;
  final int cookieEntries;
  final String brandHandle;
  final String defaultTopic;
  final String defaultHashtags;
  final String? cloudZipPath;
  final int cloudZipBytes;

  const LocalCredentialsSnapshot({
    this.hasClientSecrets = false,
    this.clientSecretsPath,
    this.hasTokenJson = false,
    this.tokenJsonPath,
    this.hasInstagramJson = false,
    this.igUserId = '',
    this.igAccessToken = '',
    this.igUsername = '',
    this.igName = '',
    this.igPageId = '',
    this.igAppId = '',
    this.hasCookies = false,
    this.cookieEntries = 0,
    this.brandHandle = '',
    this.defaultTopic = 'Gaming Highlights',
    this.defaultHashtags = '#Shorts #Highlights #Gaming',
    this.cloudZipPath,
    this.cloudZipBytes = 0,
  });
}

class ActionResult {
  final bool ok;
  final String message;
  final String? path;

  const ActionResult({
    required this.ok,
    required this.message,
    this.path,
  });
}

class EngineBridge {
  final EnginePaths paths;

  const EngineBridge(this.paths);

  String _p(String dir, String file) => '$dir${Platform.pathSeparator}$file';

  /// Checks whether Python and required packages are runnable and returns (ready, versionLabel).
  Future<(bool, String)> checkPythonRuntime() async {
    try {
      final res = await Process.run(
        paths.pythonExe,
        [
          '-c',
          'import sys, importlib.util; '
              'v = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"; '
              'missing_auth = [m for m in ("requests","google_auth_oauthlib","googleapiclient") if importlib.util.find_spec(m) is None]; '
              'missing_clip = [m for m in ("cv2","yt_dlp","faster_whisper") if importlib.util.find_spec(m) is None]; '
              'print(v); print(",".join(missing_auth)); print(",".join(missing_clip))',
        ],
        workingDirectory: paths.projectDir,
      ).timeout(const Duration(seconds: 8));
      if (res.exitCode == 0) {
        final lines = res.stdout
            .toString()
            .split(RegExp(r'\r?\n'))
            .map((e) => e.trim())
            .toList();
        final ver = lines.isNotEmpty && lines[0].isNotEmpty ? lines[0] : '';
        final missingAuth =
            lines.length > 1 && lines[1].isNotEmpty ? lines[1] : '';
        final missingClip =
            lines.length > 2 && lines[2].isNotEmpty ? lines[2] : '';
        if (missingAuth.isNotEmpty) {
          return (false, 'Missing: $missingAuth');
        }
        if (missingClip.isNotEmpty) {
          return (true, 'Python $ver (Auth/Cloud Ready)');
        }
        return (true, ver.isNotEmpty ? 'Python $ver' : 'Python Ready');
      }
    } catch (_) {}
    return (false, 'Python Missing');
  }

  /// Opens a native Windows Explorer OpenFileDialog using PowerShell WinForms (zero extra packages).
  Future<String?> pickWindowsFile({
    required String title,
    required String filter,
  }) async {
    final safeTitle = title.replaceAll("'", "''");
    final safeFilter = filter.replaceAll("'", "''");
    final script =
        "Add-Type -AssemblyName System.Windows.Forms; "
        "\$owner = New-Object System.Windows.Forms.Form; "
        "\$owner.TopMost = \$true; "
        "\$dialog = New-Object System.Windows.Forms.OpenFileDialog; "
        "\$dialog.Title = '$safeTitle'; "
        "\$dialog.Filter = '$safeFilter'; "
        "if (\$dialog.ShowDialog(\$owner) -eq [System.Windows.Forms.DialogResult]::OK) { "
        "Write-Output \$dialog.FileName }; "
        "\$owner.Dispose()";

    try {
      final res = await Process.run(
        'powershell.exe',
        ['-NoProfile', '-STA', '-Command', script],
      );
      if (res.exitCode == 0) {
        final out = res.stdout.toString().trim();
        if (out.isNotEmpty && File(out).existsSync()) {
          return out;
        }
      }
    } catch (_) {}
    return null;
  }

  String? _findFirstExisting(List<String> candidates) {
    for (final c in candidates) {
      if (File(c).existsSync()) return c;
    }
    return null;
  }

  /// Scans credentials, engine, and config files on disk honestly with zero fabricated defaults.
  Future<LocalCredentialsSnapshot> readLocalSnapshot() async {
    // 1. client_secrets.json
    final secretCandidates = <String>[
      _p(paths.credentialsDir, 'client_secrets.json'),
      _p(paths.credentialsDir, 'client_secret.json'),
      _p(paths.engineDir, 'client_secrets.json'),
      _p(paths.engineDir, 'client_secret.json'),
    ];
    for (final dirPath in [paths.credentialsDir, paths.engineDir]) {
      final d = Directory(dirPath);
      if (d.existsSync()) {
        for (final ent in d.listSync()) {
          if (ent is File) {
            final name = ent.uri.pathSegments.last.toLowerCase();
            if (name.startsWith('client_secret') && name.endsWith('.json')) {
              secretCandidates.add(ent.path);
            }
          }
        }
      }
    }
    final clientSecretsPath = _findFirstExisting(secretCandidates);

    // 2. token.json
    final tokenPath = _findFirstExisting([
      _p(paths.credentialsDir, 'token.json'),
      _p(paths.engineDir, 'token.json'),
    ]);

    // 3. instagram_credentials.json
    String igUserId = '';
    String igToken = '';
    String igUsername = '';
    String igName = '';
    String igPageId = '';
    String igAppId = '';
    bool hasIg = false;
    final igPath = _findFirstExisting([
      _p(paths.credentialsDir, 'instagram_credentials.json'),
      _p(paths.engineDir, 'instagram_credentials.json'),
    ]);
    if (igPath != null) {
      try {
        final decoded = jsonDecode(await File(igPath).readAsString());
        if (decoded is Map<String, dynamic>) {
          igUserId = (decoded['ig_user_id'] ?? '').toString().trim();
          igToken = (decoded['access_token'] ?? '').toString().trim();
          igUsername = (decoded['username'] ?? '').toString().trim();
          igName = (decoded['name'] ?? '').toString().trim();
          igPageId = (decoded['page_id'] ?? '').toString().trim();
          igAppId = (decoded['app_id'] ?? '').toString().trim();
          hasIg = igUserId.isNotEmpty && igToken.isNotEmpty;
        }
      } catch (_) {}
    }

    // 4. cookies.txt
    bool hasCookies = false;
    int cookieEntries = 0;
    final ckPath = _findFirstExisting([
      _p(paths.credentialsDir, 'cookies.txt'),
      _p(paths.engineDir, 'cookies.txt'),
    ]);
    if (ckPath != null) {
      try {
        final lines = await File(ckPath).readAsLines();
        cookieEntries = lines
            .where((l) =>
                l.trim().isNotEmpty &&
                !l.trimLeft().startsWith('#') &&
                l.contains('\t'))
            .length;
        hasCookies = cookieEntries > 0;
      } catch (_) {}
    }

    // 5. config.json
    String brandHandle = '';
    String defaultTopic = 'Gaming Highlights';
    String defaultHashtags = '#Shorts #Highlights #Gaming';
    final cfgPath = _findFirstExisting([
      _p(paths.projectDir, 'config.json'),
      _p(paths.engineDir, 'config.json'),
    ]);
    if (cfgPath != null) {
      try {
        final decoded = jsonDecode(await File(cfgPath).readAsString());
        if (decoded is Map<String, dynamic>) {
          final rawHandle = (decoded['brand_handle'] ?? '').toString().trim();
          brandHandle = rawHandle.replaceFirst('@', '').trim();
          final dt = (decoded['default_topic'] ??
                  decoded['channel_niche'] ??
                  decoded['default_niche'] ??
                  '')
              .toString()
              .trim();
          if (dt.isNotEmpty) defaultTopic = dt;
          final rawTags = decoded['default_hashtags'];
          if (rawTags is List) {
            final joined = rawTags
                .map((e) => e.toString().trim().replaceFirst('#', ''))
                .where((e) => e.isNotEmpty)
                .map((e) => '#$e')
                .join(' ');
            if (joined.isNotEmpty) defaultHashtags = joined;
          } else {
            final dh = (rawTags ?? '').toString().trim();
            if (dh.isNotEmpty) defaultHashtags = dh;
          }
        }
      } catch (_) {}
    }

    // 6. Cloud ZIP
    final zipPath = _findFirstExisting([
      _p(_p(paths.projectDir, 'build'), 'StreamClipBot_Cloud.zip'),
      _p(paths.projectDir, 'StreamClipBot_Cloud.zip'),
      _p(paths.kaggleStudioDir, 'StreamClipBot_Cloud.zip'),
    ]);
    int zipBytes = 0;
    if (zipPath != null) {
      try {
        zipBytes = File(zipPath).lengthSync();
      } catch (_) {}
    }

    return LocalCredentialsSnapshot(
      hasClientSecrets: clientSecretsPath != null,
      clientSecretsPath: clientSecretsPath,
      hasTokenJson: tokenPath != null,
      tokenJsonPath: tokenPath,
      hasInstagramJson: hasIg,
      igUserId: igUserId,
      igAccessToken: igToken,
      igUsername: igUsername,
      igName: igName,
      igPageId: igPageId,
      igAppId: igAppId,
      hasCookies: hasCookies,
      cookieEntries: cookieEntries,
      brandHandle: brandHandle,
      defaultTopic: defaultTopic,
      defaultHashtags: defaultHashtags,
      cloudZipPath: zipPath,
      cloudZipBytes: zipBytes,
    );
  }

  Future<ActionResult> importClientSecrets(String sourcePath) async {
    try {
      final raw = await File(sourcePath).readAsString();
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic> ||
          (!decoded.containsKey('installed') && !decoded.containsKey('web'))) {
        return const ActionResult(
          ok: false,
          message:
              'Invalid Google OAuth JSON. Expected "installed" or "web" client configuration.',
        );
      }
      final formatted = const JsonEncoder.withIndent('  ').convert(decoded);
      await Directory(paths.credentialsDir).create(recursive: true);
      await Directory(paths.engineDir).create(recursive: true);

      final credTarget = _p(paths.credentialsDir, 'client_secrets.json');
      final engTarget = _p(paths.engineDir, 'client_secrets.json');
      await File(credTarget).writeAsString(formatted);
      await File(engTarget).writeAsString(formatted);

      return ActionResult(
        ok: true,
        message: 'Imported client_secrets.json to credentials & engine.',
        path: credTarget,
      );
    } catch (e) {
      return ActionResult(
        ok: false,
        message: 'Failed to read client_secrets.json: $e',
      );
    }
  }

  /// Syncs token.json bidirectionally between credentials/ and engine/ (preserving whichever is newer).
  Future<void> syncTokenToCredentials() async {
    final credTok = File(_p(paths.credentialsDir, 'token.json'));
    final engTok = File(_p(paths.engineDir, 'token.json'));
    try {
      await Directory(paths.credentialsDir).create(recursive: true);
      await Directory(paths.engineDir).create(recursive: true);
      final credExists = credTok.existsSync() && credTok.lengthSync() > 0;
      final engExists = engTok.existsSync() && engTok.lengthSync() > 0;
      if (credExists && !engExists) {
        await credTok.copy(engTok.path);
      } else if (engExists && !credExists) {
        await engTok.copy(credTok.path);
      } else if (credExists && engExists) {
        if (credTok.lastModifiedSync().isAfter(engTok.lastModifiedSync())) {
          await credTok.copy(engTok.path);
        } else if (engTok.lastModifiedSync().isAfter(credTok.lastModifiedSync())) {
          await engTok.copy(credTok.path);
        }
      }
    } catch (_) {}
  }

  Future<ActionResult> clearYouTubeAuthFiles() async {
    try {
      for (final file in [
        _p(paths.credentialsDir, 'token.json'),
        _p(paths.engineDir, 'token.json'),
        _p(paths.credentialsDir, 'channel_cache.json'),
        _p(paths.engineDir, 'channel_cache.json'),
      ]) {
        final f = File(file);
        if (f.existsSync()) {
          await f.delete();
        }
      }
      return const ActionResult(
        ok: true,
        message: 'Cleared local YouTube OAuth token & channel cache.',
      );
    } catch (e) {
      return ActionResult(ok: false, message: 'Failed to clear tokens: $e');
    }
  }

  bool _looksLikePlaceholder(String v) {
    final s = v.trim();
    if (s.isEmpty) return true;
    final up = s.toUpperCase();
    return up.startsWith('YOUR_') ||
        up.contains('REPLACE_WITH') ||
        up.contains('PLACEHOLDER') ||
        up.startsWith('EAAB...');
  }

  Future<ActionResult> saveInstagramCredentials({
    required String igUserId,
    required String accessToken,
    required String username,
    required String name,
    required String pageId,
    String appId = '',
  }) async {
    final cleanId = igUserId.trim();
    final cleanToken = accessToken.trim();
    if (_looksLikePlaceholder(cleanId) || _looksLikePlaceholder(cleanToken)) {
      return const ActionResult(
        ok: false,
        message: 'A real Instagram Business User ID and Meta Access Token are required.',
      );
    }
    try {
      await Directory(paths.credentialsDir).create(recursive: true);
      await Directory(paths.engineDir).create(recursive: true);
      final credTarget =
          _p(paths.credentialsDir, 'instagram_credentials.json');
      final engTarget = _p(paths.engineDir, 'instagram_credentials.json');

      // Preserve optional existing app_id / page_id / name if not explicitly cleared
      String preservedAppId = appId.trim();
      if (preservedAppId.isEmpty) {
        final existingPath = _findFirstExisting([credTarget, engTarget]);
        if (existingPath != null) {
          try {
            final parsed = jsonDecode(await File(existingPath).readAsString());
            if (parsed is Map<String, dynamic>) {
              preservedAppId = (parsed['app_id'] ?? '').toString().trim();
            }
          } catch (_) {}
        }
      }

      final cleanHandle = username.trim().replaceFirst('@', '');
      final payload = <String, dynamic>{
        'ig_user_id': cleanId,
        'access_token': cleanToken,
        'username': cleanHandle,
        'name': name.trim().isNotEmpty ? name.trim() : cleanHandle,
        'page_id': pageId.trim(),
      };
      if (preservedAppId.isNotEmpty) {
        payload['app_id'] = preservedAppId;
      }

      final formatted = const JsonEncoder.withIndent('  ').convert(payload);
      await File(credTarget).writeAsString(formatted);
      await File(engTarget).writeAsString(formatted);

      return ActionResult(
        ok: true,
        message: 'Saved Instagram Graph API credentials.',
        path: credTarget,
      );
    } catch (e) {
      return ActionResult(
        ok: false,
        message: 'Failed to save Instagram credentials: $e',
      );
    }
  }

  Future<ActionResult> importInstagramCredentials(String sourcePath) async {
    try {
      final raw = await File(sourcePath).readAsString();
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) {
        return const ActionResult(
          ok: false,
          message: 'Invalid JSON file. Expected an object with ig_user_id and access_token.',
        );
      }
      final igUserId = (decoded['ig_user_id'] ?? '').toString().trim();
      final accessToken = (decoded['access_token'] ?? '').toString().trim();
      if (_looksLikePlaceholder(igUserId) || _looksLikePlaceholder(accessToken)) {
        return const ActionResult(
          ok: false,
          message: 'Imported file is missing a valid ig_user_id or access_token.',
        );
      }
      return await saveInstagramCredentials(
        igUserId: igUserId,
        accessToken: accessToken,
        username: (decoded['username'] ?? '').toString(),
        name: (decoded['name'] ?? '').toString(),
        pageId: (decoded['page_id'] ?? '').toString(),
        appId: (decoded['app_id'] ?? '').toString(),
      );
    } catch (e) {
      return ActionResult(
        ok: false,
        message: 'Failed to import instagram_credentials.json: $e',
      );
    }
  }

  Future<ActionResult> importCookiesTxt(String sourcePath) async {
    try {
      final file = File(sourcePath);
      final bytes = await file.length();
      if (bytes == 0) {
        return const ActionResult(
          ok: false,
          message: 'Selected cookies.txt file is empty.',
        );
      }
      if (bytes > 5 * 1024 * 1024) {
        return const ActionResult(
          ok: false,
          message: 'Selected file exceeds 5 MB limit for cookies.txt.',
        );
      }
      final text = await file.readAsString();
      final lines = text
          .split(RegExp(r'\r?\n'))
          .where((l) =>
              l.trim().isNotEmpty &&
              !l.trimLeft().startsWith('#') &&
              l.contains('\t'))
          .toList();
      if (lines.isEmpty) {
        return const ActionResult(
          ok: false,
          message:
              'Invalid cookies.txt format (expected Netscape tab-separated cookie rows).',
        );
      }
      await Directory(paths.credentialsDir).create(recursive: true);
      await Directory(paths.engineDir).create(recursive: true);

      final normalized = '${text.trim()}\n';
      final credTarget = _p(paths.credentialsDir, 'cookies.txt');
      final engTarget = _p(paths.engineDir, 'cookies.txt');
      await File(credTarget).writeAsString(normalized);
      await File(engTarget).writeAsString(normalized);

      return ActionResult(
        ok: true,
        message: 'Loaded ${lines.length} cookie entries.',
        path: credTarget,
      );
    } catch (e) {
      return ActionResult(
        ok: false,
        message: 'Failed to import cookies.txt: $e',
      );
    }
  }

  Future<ActionResult> saveBrandingConfig({
    required String brandHandle,
    required String defaultTopic,
    required String defaultHashtags,
  }) async {
    try {
      final handleText = brandHandle.trim();
      final normalizedHandle = handleText.isEmpty
          ? ''
          : handleText.replaceFirst('@', '').trim();
      final topicVal = defaultTopic.trim().isNotEmpty
          ? defaultTopic.trim()
          : 'Gaming Highlights';
      final rawTags = defaultHashtags
          .split(RegExp(r'[\s,]+'))
          .map((t) => t.trim().replaceFirst('#', ''))
          .where((t) => t.isNotEmpty)
          .toList();
      final tagsList = rawTags.isNotEmpty ? rawTags : ['Shorts', 'Viral', 'Clips'];

      // Preserve existing optional fields (e.g. instagram_footer) if config.json already exists
      final rootConfig = _p(paths.projectDir, 'config.json');
      Map<String, dynamic> existing = {};
      if (File(rootConfig).existsSync()) {
        try {
          final parsed = jsonDecode(await File(rootConfig).readAsString());
          if (parsed is Map<String, dynamic>) existing = parsed;
        } catch (_) {}
      }

      final payload = <String, dynamic>{
        'brand_handle': normalizedHandle,
        'channel_niche': topicVal,
        'default_topic': topicVal,
        'default_hashtags': tagsList,
        'instagram_footer': (existing['instagram_footer'] ?? '').toString(),
      };
      final formatted = const JsonEncoder.withIndent('  ').convert(payload);

      await Directory(paths.engineDir).create(recursive: true);
      final engineConfig = _p(paths.engineDir, 'config.json');
      await File(rootConfig).writeAsString(formatted);
      await File(engineConfig).writeAsString(formatted);

      return ActionResult(
        ok: true,
        message: 'Saved branding & defaults to config.json.',
        path: rootConfig,
      );
    } catch (e) {
      return ActionResult(ok: false, message: 'Failed to save config.json: $e');
    }
  }

  String readRawTokenJson() {
    final path = _findFirstExisting([
      _p(paths.credentialsDir, 'token.json'),
      _p(paths.engineDir, 'token.json'),
    ]);
    if (path == null) return '';
    try {
      final raw = File(path).readAsStringSync().trim();
      final parsed = jsonDecode(raw);
      return jsonEncode(parsed);
    } catch (_) {
      try {
        return File(path).readAsStringSync().trim();
      } catch (_) {
        return '';
      }
    }
  }

  String readRawCookiesTxt() {
    final path = _findFirstExisting([
      _p(paths.credentialsDir, 'cookies.txt'),
      _p(paths.engineDir, 'cookies.txt'),
    ]);
    if (path == null) return '';
    try {
      return File(path).readAsStringSync().trim();
    } catch (_) {
      return '';
    }
  }

  /// Calls `kaggle_studio/token_manager.py --build-zip` and falls back to portable POSIX ZIP packaging if needed.
  Future<ActionResult> buildCloudZip() async {
    final buildDir = _p(paths.projectDir, 'build');
    await Directory(buildDir).create(recursive: true);
    final zipOut = _p(buildDir, 'StreamClipBot_Cloud.zip');
    final zipCandidates = [
      zipOut,
      _p(paths.projectDir, 'StreamClipBot_Cloud.zip'),
      _p(paths.kaggleStudioDir, 'StreamClipBot_Cloud.zip'),
    ];
    final beforeTimes = <String, DateTime?>{
      for (final p in zipCandidates)
        p: File(p).existsSync() ? File(p).lastModifiedSync() : null,
    };

    // 1. Primary invocation via kaggle_studio/token_manager.py --build-zip
    final tmFile = File(paths.tokenManagerPath);
    if (tmFile.existsSync()) {
      try {
        final res = await Process.run(
          paths.pythonExe,
          [paths.tokenManagerPath, '--build-zip'],
          workingDirectory: paths.projectDir,
        );
        final combined = '${res.stdout}\n${res.stderr}'.trim();
        for (final p in zipCandidates) {
          final f = File(p);
          if (f.existsSync() && f.lengthSync() > 0) {
            final prev = beforeTimes[p];
            final nowMod = f.lastModifiedSync();
            if (prev == null ||
                nowMod.isAfter(prev) ||
                combined.toLowerCase().contains('.zip')) {
              return ActionResult(
                ok: true,
                message: 'Built Kaggle Cloud ZIP (${_formatBytes(f.lengthSync())}).',
                path: p,
              );
            }
          }
        }
      } catch (_) {}
    }

    // 2. Portable POSIX-slash ZIP builder fallback if token_manager.py has no CLI entrypoint yet
    const pyScript = r'''
import os, sys, zipfile

engine_dir, creds_dir, zip_out = sys.argv[1], sys.argv[2], sys.argv[3]
if not os.path.isdir(engine_dir):
    raise RuntimeError(f"Engine directory not found: {engine_dir}")

def pick_file(name):
    for d in (creds_dir, engine_dir):
        p = os.path.join(d, name)
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    return None

entries = []
cli_worker = os.path.join(engine_dir, "cli_worker.py")
if os.path.isfile(cli_worker):
    entries.append((cli_worker, "cli_worker.py"))

for cname in ("client_secrets.json", "token.json", "instagram_credentials.json", "config.json"):
    cp = pick_file(cname)
    if cp:
        entries.append((cp, cname))

scripts_dir = os.path.join(engine_dir, "scripts")
if os.path.isdir(scripts_dir):
    for fn in sorted(os.listdir(scripts_dir)):
        if fn.endswith(".py"):
            entries.append((os.path.join(scripts_dir, fn), f"scripts/{fn}"))

skill_base = os.path.join(engine_dir, "skills", "youtube-agent-skill")
for sub in ("skills", "templates"):
    sub_dir = os.path.join(skill_base, sub)
    if os.path.isdir(sub_dir):
        for r, _, files in os.walk(sub_dir):
            if "__pycache__" in r:
                continue
            for fn in sorted(files):
                full_p = os.path.join(r, fn)
                rel_p = os.path.relpath(full_p, engine_dir).replace("\\", "/")
                entries.append((full_p, rel_p))

with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED) as zf:
    for src, arc in entries:
        zf.write(src, arc)

print(f"ZIP_OK|{zip_out}|{len(entries)}|{os.path.getsize(zip_out)}")
''';

    try {
      final res = await Process.run(
        paths.pythonExe,
        ['-c', pyScript, paths.engineDir, paths.credentialsDir, zipOut],
        workingDirectory: paths.projectDir,
      );
      final out = res.stdout.toString().trim();
      if (res.exitCode == 0 && out.contains('ZIP_OK|')) {
        final f = File(zipOut);
        final sizeStr = f.existsSync() ? _formatBytes(f.lengthSync()) : '';
        return ActionResult(
          ok: true,
          message: 'Built StreamClipBot_Cloud.zip ($sizeStr) with Kaggle POSIX paths.',
          path: zipOut,
        );
      }
      final err = res.stderr.toString().trim();
      return ActionResult(
        ok: false,
        message: err.isNotEmpty ? err : 'Cloud ZIP build failed.',
      );
    } catch (e) {
      return ActionResult(
        ok: false,
        message: 'Could not run Python Cloud ZIP builder: $e',
      );
    }
  }

  static String _formatBytes(int bytes) {
    if (bytes >= 1024 * 1024) {
      return '${(bytes / (1024 * 1024)).toStringAsFixed(2)} MB';
    }
    if (bytes >= 1024) {
      return '${(bytes / 1024).toStringAsFixed(1)} KB';
    }
    return '$bytes B';
  }
}

enum KaggleCellMode {
  bootstrap,
  injectToken,
  injectCookies,
  verify,
  autoTopic,
  fromLink,
}

class KaggleCellGenerator {
  KaggleCellGenerator._();

  static String buildCell({
    required KaggleCellMode mode,
    required String rawTokenJson,
    required String rawCookiesTxt,
    required String brandHandle,
    required String topic,
    required String streamUrl,
    required String startTime,
    required String engineKey,
    required String templateLabel,
    required int windowSec,
    required int cooldownSec,
    required int maxCycles,
    required String privacy,
    required bool uploadYouTube,
    required bool uploadInstagram,
  }) {
    switch (mode) {
      case KaggleCellMode.bootstrap:
        return _bootstrapCell();
      case KaggleCellMode.injectToken:
        return _injectTokenCell(rawTokenJson);
      case KaggleCellMode.injectCookies:
        return _injectCookiesCell(rawCookiesTxt);
      case KaggleCellMode.verify:
        return _verifyCell(
          verifyYt: uploadYouTube,
          verifyIg: uploadInstagram,
          brandHandle: brandHandle,
        );
      case KaggleCellMode.autoTopic:
        return _launchCell(
          isTopic: true,
          topic: topic,
          streamUrl: streamUrl,
          startTime: startTime,
          engineKey: engineKey,
          templateLabel: templateLabel,
          windowSec: windowSec,
          cooldownSec: cooldownSec,
          maxCycles: maxCycles,
          privacy: privacy,
          uploadYouTube: uploadYouTube,
          uploadInstagram: uploadInstagram,
        );
      case KaggleCellMode.fromLink:
        return _launchCell(
          isTopic: false,
          topic: topic,
          streamUrl: streamUrl,
          startTime: startTime,
          engineKey: engineKey,
          templateLabel: templateLabel,
          windowSec: windowSec,
          cooldownSec: cooldownSec,
          maxCycles: maxCycles,
          privacy: privacy,
          uploadYouTube: uploadYouTube,
          uploadInstagram: uploadInstagram,
        );
    }
  }

  static String _bootstrapCell() {
    return '''# ==========================================================
# [STEP 1] KAGGLE CLOUD BOOTSTRAP (Run Once Per Session)
# ==========================================================
import glob
import os
import shutil
import subprocess
import sys

subprocess.check_call([
    sys.executable, '-m', 'pip', 'install', '-q', '--upgrade',
    'yt-dlp', 'faster-whisper', 'requests', 'google-api-python-client', 'google-auth-oauthlib',
])

src = glob.glob('/kaggle/input/**/cli_worker.py', recursive=True)
if src:
    dataset_dir = os.path.dirname(src[0])
    dst = '/kaggle/working/engine'
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(dataset_dir, dst)

    # Optional: copy cookies.txt if uploaded in a private Kaggle dataset
    dst_ck = os.path.join(dst, 'cookies.txt')
    if not os.path.isfile(dst_ck):
        for ck in glob.glob('/kaggle/input/**/cookies.txt', recursive=True):
            if os.path.isfile(ck) and os.path.getsize(ck) > 0:
                shutil.copy2(ck, dst_ck)
                print('Copied cookies.txt into writable engine directory.')
                break

    print('StreamClipBot engine ready at /kaggle/working/engine')
    print('Files:', os.listdir(dst))
else:
    print('Dataset not found under /kaggle/input. Attach StreamClipBot_Cloud.zip first.')
''';
  }

  static String _injectTokenCell(String rawTokenJson) {
    final cleanTok = rawTokenJson.trim();
    if (cleanTok.isEmpty) {
      return '''# ==========================================================
# [STEP 2] INJECT YOUTUBE OAUTH TOKEN INTO KAGGLE ENGINE
# ==========================================================
# No local token.json was detected on this machine yet.
# 1. Open "Connections & Keys" in StreamClipBot.
# 2. Import your client_secrets.json and click "Connect YouTube".
# 3. Return here and copy the generated cell with your live token.
''';
    }
    final tokLiteral = jsonEncode(cleanTok);
    return '''# ==========================================================
# [STEP 2] INJECT YOUTUBE OAUTH TOKEN INTO KAGGLE ENGINE
# Keep your Kaggle Notebook PRIVATE while credentials are embedded.
# ==========================================================
import os

ENGINE_DIR = '/kaggle/working/engine'
os.makedirs(ENGINE_DIR, exist_ok=True)

fresh_token = $tokLiteral

with open(os.path.join(ENGINE_DIR, 'token.json'), 'w', encoding='utf-8') as f:
    f.write(fresh_token)

cache_file = os.path.join(ENGINE_DIR, 'channel_cache.json')
if os.path.exists(cache_file):
    os.remove(cache_file)

print('Fresh token.json written to /kaggle/working/engine/token.json')
''';
  }

  static String _injectCookiesCell(String rawCookiesTxt) {
    final cleanCk = rawCookiesTxt.trim();
    if (cleanCk.isEmpty) {
      return '''# ==========================================================
# [OPTIONAL] YOUTUBE DOWNLOAD COOKIES (FOR KAGGLE BOT CHECK)
# ==========================================================
# No local cookies.txt is loaded yet.
#
# Option A (No cookies required):
#   Use "From Link (Twitch / YT)" with a Twitch/Kick VOD URL, or run locally.
#
# Option B (For YouTube downloads on Kaggle):
#   1. Export Netscape cookies.txt using a secondary browser session.
#   2. Import cookies.txt in "Connections & Keys".
#   3. Keep your Kaggle notebook PRIVATE and paste the generated cell here.
''';
    }
    final ckLiteral = jsonEncode('$cleanCk\n');
    return '''# ==========================================================
# [OPTIONAL] WRITE YT-DLP COOKIES TO KAGGLE ENGINE
# Keep this Kaggle Notebook PRIVATE while cookies are embedded!
# ==========================================================
import os

ENGINE_DIR = '/kaggle/working/engine'
os.makedirs(ENGINE_DIR, exist_ok=True)

cookies_txt = $ckLiteral

ck_path = os.path.join(ENGINE_DIR, 'cookies.txt')
with open(ck_path, 'w', encoding='utf-8', newline='\\n') as f:
    f.write(cookies_txt)

print(f'Wrote cookies.txt ({os.path.getsize(ck_path)} bytes) to {ck_path}')
''';
  }

  static String _verifyCell({
    required bool verifyYt,
    required bool verifyIg,
    required String brandHandle,
  }) {
    if (!verifyYt && !verifyIg) {
      return '# Enable YouTube and/or Instagram verification on the left to generate code.\n';
    }
    final suffix = brandHandle.trim().isNotEmpty ? ' (${brandHandle.trim()})' : '';
    final checks = <String>[
      if (verifyYt) "_run_check('check_auth', ${jsonEncode('YouTube$suffix')})",
      if (verifyIg) "_run_check('check_insta', ${jsonEncode('Instagram$suffix')})",
    ].join('\n');

    return '''# ==========================================================
# [VERIFY] CHECK CONNECTED YOUTUBE & INSTAGRAM CREDENTIALS
# ==========================================================
import json
import subprocess
import sys

WORKER = '/kaggle/working/engine/cli_worker.py'

def _run_check(action, label):
    print(f'--- Checking {label} ---')
    res = subprocess.run([sys.executable, WORKER, '--action', action], capture_output=True, text=True)
    found = None
    for line in res.stdout.splitlines():
        line = line.strip()
        if line.startswith('{') and line.endswith('}'):
            try:
                obj = json.loads(line)
                if obj.get('type') in ('auth_result', 'insta_auth'):
                    found = obj
            except Exception:
                pass
    if found and found.get('connected'):
        info = found.get('channel') or found.get('account') or {}
        name = info.get('title') or info.get('name') or 'Verified'
        handle = info.get('custom_url') or info.get('username') or ''
        print(f'ONLINE: {name} ({handle})\\n')
    else:
        print(f'NOT CONNECTED: Check credentials/token for {label}\\n')

$checks
''';
  }

  static String _launchCell({
    required bool isTopic,
    required String topic,
    required String streamUrl,
    required String startTime,
    required String engineKey,
    required String templateLabel,
    required int windowSec,
    required int cooldownSec,
    required int maxCycles,
    required String privacy,
    required bool uploadYouTube,
    required bool uploadInstagram,
  }) {
    final targets = <String>[
      if (uploadYouTube) 'YouTube Shorts',
      if (uploadInstagram) 'Instagram Reels',
    ];
    final targetDesc = targets.isNotEmpty ? targets.join(' + ') : 'Local Save Only';

    final varBlock = isTopic
        ? 'TOPIC = ${jsonEncode(topic.trim().isEmpty ? 'Gaming Highlights' : topic.trim())}'
        : 'STREAM_URL = ${jsonEncode(streamUrl.trim())}\nSTART_TIME = ${jsonEncode(startTime.trim().isEmpty ? '00:00:00' : startTime.trim())}';

    final actionArgs = isTopic
        ? "    '--action', 'auto_topic',\n    '--topic', TOPIC,"
        : "    '--action', 'loop',\n    '--url', STREAM_URL,\n    '--start', START_TIME,";

    final flags = <String>[
      "    '--headless',",
      "    '--autopilot',",
      if (!uploadYouTube) "    '--no-yt',",
      if (uploadInstagram) "    '--insta',",
    ].join('\n');

    final headerLabel = isTopic
        ? 'TOPIC AUTOPILOT'
        : 'DIRECT LINK AUTOPILOT (Twitch / YouTube / VOD)';

    return '''# ==========================================================
# [LAUNCH] $headerLabel
# Targets: $targetDesc
# ==========================================================
import json
import subprocess
import sys

$varBlock
ENGINE = ${jsonEncode(engineKey)}
TEMPLATE = ${jsonEncode(templateLabel)}
WINDOW_SEC = $windowSec
COOLDOWN_SEC = $cooldownSec
MAX_CYCLES = $maxCycles  # 0 = Continuous run
PRIVACY = ${jsonEncode(privacy)}

cmd = [
    sys.executable, '-u', '/kaggle/working/engine/cli_worker.py',
$actionArgs
    '--engine', ENGINE,
    '--template', TEMPLATE,
    '--window', str(WINDOW_SEC),
    '--cooldown', str(COOLDOWN_SEC),
    '--max-cycles', str(MAX_CYCLES),
    '--privacy', PRIVACY,
$flags
]

print(f'Launching StreamClipBot | Engine={ENGINE} | Targets=$targetDesc\\n')

process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for raw_line in process.stdout:
    line = raw_line.strip()
    if not line:
        continue
    if 'fontselect:' in line or '[Parsed_ass' in line:
        continue
    if line.startswith('{') and line.endswith('}'):
        try:
            ev = json.loads(line)
            etype = ev.get('type', '')
            if etype == 'log':
                print(f"[{ev.get('level', 'INFO')}] {ev.get('message')}")
            elif etype == 'progress':
                print(f"Cycle #{ev.get('cycle', 1)}: {ev.get('status')} ({int(ev.get('pct', 0) * 100)}%)")
            elif etype == 'clip_ready':
                c = ev.get('clip', {})
                print(f"CLIP READY: {c.get('title')} | YT={c.get('youtube_url')} | IG={c.get('instagram_url')}")
            elif etype == 'error':
                print(f"ERROR: {ev.get('message')}")
            else:
                print(line)
            continue
        except Exception:
            pass
    print(line)

process.wait()
print(f'\\nEngine exited with code: {process.returncode}')
''';
  }
}
