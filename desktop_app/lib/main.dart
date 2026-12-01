import 'dart:async';
import 'package:flutter/material.dart';
import 'state/studio_controller.dart';
import 'theme/studio_theme.dart';
import 'views/autopilot_studio_view.dart';
import 'views/connections_view.dart';
import 'views/kaggle_cloud_view.dart';
import 'views/live_console_view.dart';
import 'views/media_vault_view.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const StreamClipBotApp());
}

class StreamClipBotApp extends StatelessWidget {
  const StreamClipBotApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'StreamClipBot — Open Source AI Shorts & Reels Studio',
      debugShowCheckedModeBanner: false,
      theme: buildStudioTheme(),
      home: const StudioWorkspaceShell(),
    );
  }
}

class StudioWorkspaceShell extends StatefulWidget {
  const StudioWorkspaceShell({super.key});

  @override
  State<StudioWorkspaceShell> createState() => _StudioWorkspaceShellState();
}

class _StudioWorkspaceShellState extends State<StudioWorkspaceShell> {
  late final StudioController _controller;
  StreamSubscription<String>? _noticeSub;

  static const _pageMeta = <(String, String)>[
    ('Autopilot Studio', 'Autonomous highlight discovery & dual publishing'),
    ('Kaggle Cloud', 'Free cloud GPU notebook cells & dataset bundler'),
    ('Media Vault', 'Rendered 9:16 vertical clips & publish status'),
    ('Connections & Keys', 'YouTube OAuth, optional Instagram & branding config'),
    ('Live Console', 'Real-time engine stdout telemetry & diagnostics'),
  ];

  @override
  void initState() {
    super.initState();
    _controller = StudioController();
    _noticeSub = _controller.notices.listen((msg) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
    });
    unawaited(_controller.init());
  }

  @override
  void dispose() {
    _noticeSub?.cancel();
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        return Scaffold(
          backgroundColor: StudioPalette.bgCanvas,
          body: SafeArea(
            child: Row(
              children: [
                _buildWorkspaceRail(),
                Expanded(
                  child: Column(
                    children: [
                      _buildTopCommandBar(),
                      Expanded(
                        child: IndexedStack(
                          index: _controller.activeNav,
                          children: [
                            AutopilotStudioView(controller: _controller),
                            KaggleCloudView(controller: _controller),
                            MediaVaultView(controller: _controller),
                            ConnectionsView(controller: _controller),
                            LiveConsoleView(controller: _controller),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildWorkspaceRail() {
    final c = _controller;
    final clipCount = c.clips.length;

    return Container(
      width: 224,
      decoration: const BoxDecoration(
        color: StudioPalette.bgRail,
        border: Border(
          right: BorderSide(color: StudioPalette.border, width: 1),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Compact App Header
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 14, 14),
            child: Row(
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(10),
                  child: Image.asset(
                    'assets/app_logo.png',
                    width: 38,
                    height: 38,
                    fit: BoxFit.contain,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Text(
                            'StreamClipBot',
                            style: TextStyle(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w800,
                              color: StudioPalette.ink,
                              letterSpacing: -0.2,
                            ),
                          ),
                          const SizedBox(width: 5),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 5,
                              vertical: 1.5,
                            ),
                            decoration: BoxDecoration(
                              color: StudioPalette.indigoSoft,
                              border: Border.all(
                                color: StudioPalette.voltLime,
                                width: 0.9,
                              ),
                              borderRadius: BorderRadius.circular(5),
                            ),
                            child: const Text(
                              'OSS',
                              style: TextStyle(
                                fontSize: 9,
                                fontWeight: FontWeight.w800,
                                color: StudioPalette.indigo,
                              ),
                            ),
                          ),
                        ],
                      ),
                      const Text(
                        'AI Shorts & Reels',
                        style: TextStyle(
                          fontSize: 10.5,
                          color: StudioPalette.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),

          const Divider(height: 1, color: StudioPalette.border),

          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(12, 16, 12, 12),
              children: [
                const _RailSectionHeader('WORKSPACE'),
                const SizedBox(height: 6),
                _RailNavItem(
                  icon: Icons.rocket_launch_outlined,
                  label: 'Autopilot Studio',
                  selected: c.activeNav == 0,
                  onTap: () => c.setActiveNav(0),
                ),
                _RailNavItem(
                  icon: Icons.cloud_outlined,
                  label: 'Kaggle Cloud',
                  selected: c.activeNav == 1,
                  onTap: () => c.setActiveNav(1),
                ),
                _RailNavItem(
                  icon: Icons.video_library_outlined,
                  label: 'Media Vault',
                  selected: c.activeNav == 2,
                  badge: clipCount > 0 ? '$clipCount' : null,
                  onTap: () => c.setActiveNav(2),
                ),
                const SizedBox(height: 18),
                const _RailSectionHeader('SYSTEM'),
                const SizedBox(height: 6),
                _RailNavItem(
                  icon: Icons.vpn_key_outlined,
                  label: 'Connections & Keys',
                  selected: c.activeNav == 3,
                  statusDotColor: (c.ytVerified || c.igVerified)
                      ? StudioPalette.emerald
                      : StudioPalette.amber,
                  onTap: () => c.setActiveNav(3),
                ),
                _RailNavItem(
                  icon: Icons.terminal_rounded,
                  label: 'Live Console',
                  selected: c.activeNav == 4,
                  badge: c.isRunning ? 'LIVE' : null,
                  badgeColor: StudioPalette.coral,
                  onTap: () => c.setActiveNav(4),
                ),
              ],
            ),
          ),

          // Bottom Compact System Readiness Card
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
            child: Container(
              padding: const EdgeInsets.all(11),
              decoration: studioCardDecoration(
                color: StudioPalette.bgSurface,
                radius: 10,
                elevated: false,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'SYSTEM READINESS',
                    style: TextStyle(
                      fontSize: 9.5,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 0.7,
                      color: StudioPalette.textSecondary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  _ReadinessRow(
                    label: 'Python',
                    value: c.pythonChecking
                        ? 'Checking...'
                        : c.pythonStatusLabel,
                    dotColor: c.pythonChecking
                        ? StudioPalette.indigo
                        : (c.pythonReady
                            ? StudioPalette.emerald
                            : StudioPalette.crimson),
                  ),
                  const SizedBox(height: 6),
                  _ReadinessRow(
                    label: 'YouTube',
                    value: c.ytChecking
                        ? 'Verifying...'
                        : (c.ytVerified
                            ? (c.channelInfo?['title'] ?? 'Connected')
                                .toString()
                            : 'Not Connected'),
                    dotColor: c.ytChecking
                        ? StudioPalette.indigo
                        : (c.ytVerified
                            ? StudioPalette.emerald
                            : StudioPalette.textMuted),
                    onTap: () => c.setActiveNav(3),
                  ),
                  const SizedBox(height: 6),
                  _ReadinessRow(
                    label: 'Instagram',
                    value: c.igChecking
                        ? 'Verifying...'
                        : (c.igVerified
                            ? '@${c.instaInfo?['username'] ?? 'connected'}'
                            : 'Not Connected'),
                    dotColor: c.igChecking
                        ? StudioPalette.indigo
                        : (c.igVerified
                            ? StudioPalette.emerald
                            : StudioPalette.textMuted),
                    onTap: () => c.setActiveNav(3),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTopCommandBar() {
    final c = _controller;
    final meta = _pageMeta[c.activeNav];

    late final String statusLabel;
    late final Color statusFg;
    late final Color statusBg;

    if (c.isRunning && c.cooldownRemaining > 0) {
      statusLabel = 'Cooldown ${c.cooldownRemaining}s';
      statusFg = StudioPalette.amber;
      statusBg = StudioPalette.amberSoft;
    } else if (c.isRunning) {
      statusLabel = 'Cycle #${c.activeCycle} Running';
      statusFg = StudioPalette.coral;
      statusBg = StudioPalette.coralSoft;
    } else if (!c.engineReady) {
      statusLabel = 'Engine Missing';
      statusFg = StudioPalette.crimson;
      statusBg = StudioPalette.crimsonSoft;
    } else {
      statusLabel = 'Standby';
      statusFg = StudioPalette.textSecondary;
      statusBg = StudioPalette.bgMuted;
    }

    return Container(
      height: 64,
      padding: const EdgeInsets.symmetric(horizontal: 20),
      decoration: const BoxDecoration(
        color: StudioPalette.bgSurface,
        border: Border(
          bottom: BorderSide(color: StudioPalette.border, width: 1),
        ),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Text(
                      'StreamClipBot',
                      style: TextStyle(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w600,
                        color: StudioPalette.textSecondary,
                      ),
                    ),
                    const Padding(
                      padding: EdgeInsets.symmetric(horizontal: 6),
                      child: Icon(
                        Icons.chevron_right_rounded,
                        size: 14,
                        color: StudioPalette.textMuted,
                      ),
                    ),
                    Text(
                      meta.$1,
                      style: const TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w800,
                        color: StudioPalette.ink,
                      ),
                    ),
                  ],
                ),
                Text(
                  meta.$2,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 11,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          StatusPill(
            label: statusLabel,
            foreground: statusFg,
            background: statusBg,
            dot: true,
          ),
          const SizedBox(width: 10),
          OutlinedButton.icon(
            onPressed: c.isBuildingZip ? null : c.buildCloudZip,
            icon: c.isBuildingZip
                ? const SizedBox(
                    width: 13,
                    height: 13,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.archive_outlined, size: 15),
            label: Text(
              c.isBuildingZip ? 'Building...' : 'Build Cloud ZIP',
              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
            ),
            style: OutlinedButton.styleFrom(
              foregroundColor: StudioPalette.indigo,
              side: BorderSide(
                color: StudioPalette.indigo.withValues(alpha: 0.45),
              ),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(20),
              ),
            ),
          ),
          const SizedBox(width: 8),
          OutlinedButton.icon(
            onPressed: c.openOutputsFolder,
            icon: const Icon(Icons.folder_open_outlined, size: 15),
            label: const Text(
              'Open Outputs',
              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
            ),
            style: OutlinedButton.styleFrom(
              foregroundColor: StudioPalette.ink,
              side: const BorderSide(color: StudioPalette.borderStrong),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(20),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _RailSectionHeader extends StatelessWidget {
  final String title;
  const _RailSectionHeader(this.title);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 8),
      child: Text(
        title,
        style: const TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w800,
          letterSpacing: 0.8,
          color: StudioPalette.textMuted,
        ),
      ),
    );
  }
}

class _RailNavItem extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool selected;
  final String? badge;
  final Color? badgeColor;
  final Color? statusDotColor;
  final VoidCallback onTap;

  const _RailNavItem({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
    this.badge,
    this.badgeColor,
    this.statusDotColor,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 3),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(8),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 140),
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
          decoration: BoxDecoration(
            color: selected ? StudioPalette.indigoSoft : Colors.transparent,
            borderRadius: BorderRadius.circular(8),
          ),
          child: Row(
            children: [
              Icon(
                icon,
                size: 17,
                color: selected
                    ? StudioPalette.indigo
                    : StudioPalette.textSecondary,
              ),
              const SizedBox(width: 9),
              Expanded(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12.5,
                    fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
                    color: selected
                        ? StudioPalette.indigo
                        : StudioPalette.ink,
                  ),
                ),
              ),
              if (statusDotColor != null)
                Container(
                  width: 7,
                  height: 7,
                  decoration: BoxDecoration(
                    color: statusDotColor,
                    shape: BoxShape.circle,
                  ),
                ),
              if (badge != null) ...[
                const SizedBox(width: 6),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 6,
                    vertical: 1.5,
                  ),
                  decoration: BoxDecoration(
                    color: (badgeColor ?? StudioPalette.indigo)
                        .withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    badge!,
                    style: TextStyle(
                      fontSize: 9.5,
                      fontWeight: FontWeight.w800,
                      color: badgeColor ?? StudioPalette.indigo,
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _ReadinessRow extends StatelessWidget {
  final String label;
  final String value;
  final Color dotColor;
  final VoidCallback? onTap;

  const _ReadinessRow({
    required this.label,
    required this.value,
    required this.dotColor,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final row = Row(
      children: [
        Container(
          width: 7,
          height: 7,
          decoration: BoxDecoration(color: dotColor, shape: BoxShape.circle),
        ),
        const SizedBox(width: 7),
        Text(
          label,
          style: const TextStyle(
            fontSize: 11,
            fontWeight: FontWeight.w600,
            color: StudioPalette.textSecondary,
          ),
        ),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            value,
            textAlign: TextAlign.right,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: StudioPalette.ink,
            ),
          ),
        ),
      ],
    );

    if (onTap == null) return row;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(4),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 1),
        child: row,
      ),
    );
  }
}
