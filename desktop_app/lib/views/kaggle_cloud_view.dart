import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../services/engine_bridge.dart';
import '../state/studio_controller.dart';
import '../theme/studio_theme.dart';

class KaggleCloudView extends StatefulWidget {
  final StudioController controller;

  const KaggleCloudView({super.key, required this.controller});

  @override
  State<KaggleCloudView> createState() => _KaggleCloudViewState();
}

class _KaggleCloudViewState extends State<KaggleCloudView> {
  KaggleCellMode _mode = KaggleCellMode.bootstrap;
  late TextEditingController _topicCtrl;
  final TextEditingController _urlCtrl = TextEditingController();
  final TextEditingController _startCtrl =
      TextEditingController(text: '00:00:00');

  String _engineLabel = 'Auto Smart Viral AI (Built-in High Retention)';
  String _templateLabel = 'Auto Smart (Facecam Split or Blur)';
  String _windowLabel = '10 Minutes (600s)';
  String _cooldownLabel = '10 Minutes (600s)';
  String _maxCyclesLabel = '0 (Continuous)';
  String _privacyLabel = 'unlisted';
  bool _targetYt = true;
  bool _targetIg = false;
  bool _justCopied = false;

  static const _modeMeta = <(KaggleCellMode, String, String, IconData)>[
    (
      KaggleCellMode.bootstrap,
      'Step 1: Bootstrap',
      'Install yt-dlp, whisper & stage dataset',
      Icons.download_for_offline_outlined,
    ),
    (
      KaggleCellMode.injectToken,
      'Step 2: Inject token.json',
      'Embed local YouTube OAuth token',
      Icons.vpn_key_outlined,
    ),
    (
      KaggleCellMode.injectCookies,
      'Inject cookies.txt',
      'Optional YouTube download cookies',
      Icons.cookie_outlined,
    ),
    (
      KaggleCellMode.verify,
      'Account Verify',
      'Check YouTube & Instagram connectivity',
      Icons.verified_user_outlined,
    ),
    (
      KaggleCellMode.autoTopic,
      'Topic Autopilot',
      'Auto-discover & clip trending streams',
      Icons.auto_awesome_outlined,
    ),
    (
      KaggleCellMode.fromLink,
      'From Link (Twitch / YT)',
      'Clip directly from VOD or stream URL',
      Icons.link_rounded,
    ),
  ];

  @override
  void initState() {
    super.initState();
    _topicCtrl = TextEditingController(
      text: widget.controller.localCreds.defaultTopic,
    );
    _targetIg = widget.controller.localCreds.hasInstagramJson;
  }

  @override
  void dispose() {
    _topicCtrl.dispose();
    _urlCtrl.dispose();
    _startCtrl.dispose();
    super.dispose();
  }

  int _windowSeconds() {
    if (_windowLabel.contains('300')) return 300;
    if (_windowLabel.contains('900')) return 900;
    if (_windowLabel.contains('1200')) return 1200;
    return 600;
  }

  int _cooldownSeconds() {
    if (_cooldownLabel.contains('0s')) return 0;
    if (_cooldownLabel.contains('300')) return 300;
    if (_cooldownLabel.contains('900')) return 900;
    return 600;
  }

  int _maxCyclesCount() {
    if (_maxCyclesLabel.startsWith('1 ')) return 1;
    if (_maxCyclesLabel.startsWith('3 ')) return 3;
    if (_maxCyclesLabel.startsWith('5 ')) return 5;
    return 0;
  }

  String _generatedCode() {
    final c = widget.controller;
    return KaggleCellGenerator.buildCell(
      mode: _mode,
      rawTokenJson: c.bridge.readRawTokenJson(),
      rawCookiesTxt: c.bridge.readRawCookiesTxt(),
      brandHandle: c.localCreds.brandHandle,
      topic: _topicCtrl.text,
      streamUrl: _urlCtrl.text,
      startTime: _startCtrl.text,
      engineKey: c.engineKeyForLabel(_engineLabel),
      templateLabel: _templateLabel,
      windowSec: _windowSeconds(),
      cooldownSec: _cooldownSeconds(),
      maxCycles: _maxCyclesCount(),
      privacy: _privacyLabel,
      uploadYouTube: _targetYt,
      uploadInstagram: _targetIg,
    );
  }

  Future<void> _copyCode(String code) async {
    await Clipboard.setData(ClipboardData(text: code));
    if (!mounted) return;
    setState(() => _justCopied = true);
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Copied Kaggle notebook cell to clipboard.')),
    );
    Future.delayed(const Duration(seconds: 2), () {
      if (mounted) setState(() => _justCopied = false);
    });
  }

  @override
  Widget build(BuildContext context) {
    final code = _generatedCode();
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 980;
        if (isWide) {
          return Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SizedBox(
                  width: 392,
                  child: ListView(
                    children: [
                      _buildModeSelectorCard(),
                      const SizedBox(height: 16),
                      _buildParametersCard(),
                      const SizedBox(height: 16),
                      _buildCloudZipCard(),
                    ],
                  ),
                ),
                const SizedBox(width: 20),
                Expanded(child: _buildCodeTerminalCard(code)),
              ],
            ),
          );
        }

        return ListView(
          padding: const EdgeInsets.all(20),
          children: [
            _buildModeSelectorCard(),
            const SizedBox(height: 16),
            _buildParametersCard(),
            const SizedBox(height: 16),
            _buildCloudZipCard(),
            const SizedBox(height: 16),
            SizedBox(height: 520, child: _buildCodeTerminalCard(code)),
          ],
        );
      },
    );
  }

  Widget _buildModeSelectorCard() {
    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const StudioCardHeader(
            title: 'Kaggle Notebook Cell Generator',
            subtitle: 'Select a cell step to generate ready-to-paste Python',
          ),
          const SizedBox(height: 12),
          ..._modeMeta.map((entry) {
            final selected = _mode == entry.$1;
            return Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: InkWell(
                onTap: () => setState(() => _mode = entry.$1),
                borderRadius: BorderRadius.circular(9),
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 9,
                  ),
                  decoration: BoxDecoration(
                    color: selected
                        ? StudioPalette.indigoSoft
                        : StudioPalette.bgSubtle,
                    borderRadius: BorderRadius.circular(9),
                    border: Border.all(
                      color: selected
                          ? StudioPalette.indigo
                          : StudioPalette.border,
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        entry.$4,
                        size: 17,
                        color: selected
                            ? StudioPalette.indigo
                            : StudioPalette.textSecondary,
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              entry.$2,
                              style: TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                                color: selected
                                    ? StudioPalette.indigo
                                    : StudioPalette.ink,
                              ),
                            ),
                            Text(
                              entry.$3,
                              style: const TextStyle(
                                fontSize: 11,
                                color: StudioPalette.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (selected)
                        const Icon(
                          Icons.chevron_right_rounded,
                          size: 18,
                          color: StudioPalette.indigo,
                        ),
                    ],
                  ),
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildParametersCard() {
    final creds = widget.controller.localCreds;

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const StudioCardHeader(
            title: 'Cell Configuration',
            subtitle: 'Parameters injected directly into the generated cell',
          ),
          const SizedBox(height: 12),
          if (_mode == KaggleCellMode.bootstrap)
            const Text(
              'Attach StreamClipBot_Cloud.zip as a Kaggle Dataset first, then run Step 1 once per session to install dependencies and unpack the engine into /kaggle/working/engine.',
              style: TextStyle(
                fontSize: 12,
                height: 1.45,
                color: StudioPalette.textSecondary,
              ),
            )
          else if (_mode == KaggleCellMode.injectToken) ...[
            Row(
              children: [
                StatusPill(
                  label: creds.hasTokenJson
                      ? 'token.json Ready'
                      : 'token.json Missing',
                  foreground: creds.hasTokenJson
                      ? StudioPalette.emerald
                      : StudioPalette.amber,
                  background: creds.hasTokenJson
                      ? StudioPalette.emeraldSoft
                      : StudioPalette.amberSoft,
                  dot: true,
                ),
                const Spacer(),
                if (!creds.hasTokenJson)
                  TextButton(
                    onPressed: () => widget.controller.setActiveNav(3),
                    child: const Text('Open Connections'),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              creds.hasTokenJson
                  ? 'Your local token.json will be embedded safely into the Kaggle cell. Keep your Kaggle notebook private.'
                  : 'Connect your YouTube account in Connections & Keys first to embed a live OAuth token.',
              style: const TextStyle(
                fontSize: 12,
                color: StudioPalette.textSecondary,
              ),
            ),
          ] else if (_mode == KaggleCellMode.injectCookies) ...[
            Row(
              children: [
                StatusPill(
                  label: creds.hasCookies
                      ? '${creds.cookieEntries} Cookie Entries Loaded'
                      : 'No cookies.txt Loaded',
                  foreground: creds.hasCookies
                      ? StudioPalette.emerald
                      : StudioPalette.textSecondary,
                  background: creds.hasCookies
                      ? StudioPalette.emeraldSoft
                      : StudioPalette.bgMuted,
                  dot: true,
                ),
                const Spacer(),
                TextButton(
                  onPressed: () => widget.controller.setActiveNav(3),
                  child: const Text('Import Cookies'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            const Text(
              'Optional: Only required if Kaggle cloud IPs encounter YouTube bot verification. Twitch and Kick links work without cookies.',
              style: TextStyle(
                fontSize: 12,
                color: StudioPalette.textSecondary,
              ),
            ),
          ] else if (_mode == KaggleCellMode.verify) ...[
            CheckboxListTile(
              value: _targetYt,
              contentPadding: EdgeInsets.zero,
              dense: true,
              title: const Text(
                'Verify YouTube OAuth',
                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
              ),
              onChanged: (v) => setState(() => _targetYt = v ?? true),
            ),
            CheckboxListTile(
              value: _targetIg,
              contentPadding: EdgeInsets.zero,
              dense: true,
              title: const Text(
                'Verify Instagram Graph API',
                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
              ),
              onChanged: (v) => setState(() => _targetIg = v ?? false),
            ),
          ] else ...[
            if (_mode == KaggleCellMode.autoTopic)
              TextField(
                controller: _topicCtrl,
                onChanged: (_) => setState(() {}),
                style: const TextStyle(fontSize: 12.5, color: StudioPalette.ink),
                decoration: studioInputDecoration(
                  hintText: 'Topic (e.g. Gaming Highlights)',
                  prefixIcon: Icons.search_rounded,
                  dense: true,
                ),
              )
            else ...[
              TextField(
                controller: _urlCtrl,
                onChanged: (_) => setState(() {}),
                style: const TextStyle(fontSize: 12.5, color: StudioPalette.ink),
                decoration: studioInputDecoration(
                  hintText: 'https://www.twitch.tv/videos/... or YouTube URL',
                  prefixIcon: Icons.link_rounded,
                  dense: true,
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _startCtrl,
                onChanged: (_) => setState(() {}),
                style: const TextStyle(fontSize: 12.5, color: StudioPalette.ink),
                decoration: studioInputDecoration(
                  hintText: 'Start timestamp (00:00:00)',
                  prefixIcon: Icons.schedule_rounded,
                  dense: true,
                ),
              ),
            ],
            const SizedBox(height: 10),
            StudioDropdownField(
              label: 'AI Clipper Engine',
              value: _engineLabel,
              items: const [
                'Auto Smart Viral AI (Built-in High Retention)',
                'Clips Kitty (ColinGPT9 Clips Studio Engine)',
                'Whisper Energy Peak Clipper',
              ],
              onChanged: (v) => setState(() => _engineLabel = v!),
            ),
            const SizedBox(height: 10),
            StudioDropdownField(
              label: 'Framing Layout',
              value: _templateLabel,
              items: const [
                'Auto Smart (Facecam Split or Blur)',
                'Cinematic Blur Canvas (100% Unstretched)',
                'Pro Fullscreen 9:16 (Centered Fill)',
                'Split Stack (Streamer Top + Game Bottom)',
              ],
              onChanged: (v) => setState(() => _templateLabel = v!),
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: StudioDropdownField(
                    label: 'Scan Window',
                    value: _windowLabel,
                    items: const [
                      '5 Minutes (300s)',
                      '10 Minutes (600s)',
                      '15 Minutes (900s)',
                      '20 Minutes (1200s)',
                    ],
                    onChanged: (v) => setState(() => _windowLabel = v!),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: StudioDropdownField(
                    label: 'Cooldown',
                    value: _cooldownLabel,
                    items: const [
                      'No Delay (0s)',
                      '5 Minutes (300s)',
                      '10 Minutes (600s)',
                      '15 Minutes (900s)',
                    ],
                    onChanged: (v) => setState(() => _cooldownLabel = v!),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: StudioDropdownField(
                    label: 'Max Cycles',
                    value: _maxCyclesLabel,
                    items: const [
                      '0 (Continuous)',
                      '1 Cycle (Test)',
                      '3 Cycles',
                      '5 Cycles',
                    ],
                    onChanged: (v) => setState(() => _maxCyclesLabel = v!),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: StudioDropdownField(
                    label: 'Privacy',
                    value: _privacyLabel,
                    items: const ['unlisted', 'public', 'private'],
                    onChanged: (v) => setState(() => _privacyLabel = v!),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: CheckboxListTile(
                    value: _targetYt,
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: const Text(
                      'YouTube',
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                    ),
                    onChanged: (v) => setState(() => _targetYt = v ?? true),
                  ),
                ),
                Expanded(
                  child: CheckboxListTile(
                    value: _targetIg,
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: const Text(
                      'Instagram',
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                    ),
                    onChanged: (v) => setState(() => _targetIg = v ?? false),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildCloudZipCard() {
    final c = widget.controller;
    final zipPath = c.localCreds.cloudZipPath;
    final hasZip = zipPath != null;
    final kb = (c.localCreds.cloudZipBytes / 1024).toStringAsFixed(1);

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Kaggle Dataset ZIP',
            subtitle: hasZip
                ? 'Ready ($kb KB) — upload to Kaggle Datasets'
                : 'Bundle engine + OAuth secrets with POSIX paths',
            trailing: StatusPill(
              label: hasZip ? 'Ready' : 'Not Built',
              foreground:
                  hasZip ? StudioPalette.emerald : StudioPalette.textSecondary,
              background:
                  hasZip ? StudioPalette.emeraldSoft : StudioPalette.bgMuted,
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: c.isBuildingZip ? null : c.buildCloudZip,
                  icon: c.isBuildingZip
                      ? const SizedBox(
                          width: 15,
                          height: 15,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.archive_outlined, size: 17),
                  label: Text(
                    c.isBuildingZip ? 'Building ZIP...' : 'Build Cloud ZIP',
                    style: const TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  style: FilledButton.styleFrom(
                    backgroundColor: StudioPalette.indigo,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(vertical: 11),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                ),
              ),
              if (hasZip) ...[
                const SizedBox(width: 8),
                OutlinedButton.icon(
                  onPressed: () => c.openFileExplorer(zipPath),
                  icon: const Icon(Icons.folder_open_outlined, size: 16),
                  label: const Text('Reveal'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: StudioPalette.ink,
                    side: const BorderSide(color: StudioPalette.borderStrong),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 11,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildCodeTerminalCard(String code) {
    final lineCount = code.trim().split('\n').length;
    return Container(
      decoration: BoxDecoration(
        color: StudioPalette.stoneTerminal,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: StudioPalette.stoneBorder),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 11),
            decoration: const BoxDecoration(
              color: StudioPalette.stoneHeader,
              borderRadius: BorderRadius.vertical(top: Radius.circular(11)),
              border: Border(
                bottom: BorderSide(color: StudioPalette.stoneBorder),
              ),
            ),
            child: Row(
              children: [
                const Icon(
                  Icons.code_rounded,
                  size: 16,
                  color: StudioPalette.stoneMuted,
                ),
                const SizedBox(width: 8),
                const Text(
                  'kaggle_notebook_cell.py',
                  style: TextStyle(
                    fontFamily: 'Consolas',
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: StudioPalette.stoneText,
                  ),
                ),
                const SizedBox(width: 10),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    '$lineCount lines',
                    style: const TextStyle(
                      fontFamily: 'Consolas',
                      fontSize: 10.5,
                      color: StudioPalette.stoneMuted,
                    ),
                  ),
                ),
                const Spacer(),
                FilledButton.icon(
                  onPressed: () => _copyCode(code),
                  icon: Icon(
                    _justCopied ? Icons.check_rounded : Icons.copy_rounded,
                    size: 15,
                  ),
                  label: Text(
                    _justCopied ? 'Copied!' : 'Copy Cell',
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  style: FilledButton.styleFrom(
                    backgroundColor: _justCopied
                        ? StudioPalette.emerald
                        : StudioPalette.coral,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 8,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: SelectableText(
                code,
                style: const TextStyle(
                  fontFamily: 'Consolas',
                  fontSize: 12.5,
                  height: 1.5,
                  color: StudioPalette.stoneText,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
