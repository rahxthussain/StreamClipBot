import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../state/studio_controller.dart';
import '../theme/studio_theme.dart';

class AutopilotStudioView extends StatelessWidget {
  final StudioController controller;

  const AutopilotStudioView({super.key, required this.controller});

  static const List<String> _engineOptions = [
    'Auto Smart Viral AI (Built-in High Retention)',
    'Clips Kitty (ColinGPT9 Clips Studio Engine)',
    'Whisper Energy Peak Clipper',
  ];

  static const List<String> _templateOptions = [
    'Auto Smart (Facecam Split or Blur)',
    'Cinematic Blur Canvas (100% Unstretched)',
    'Pro Fullscreen 9:16 (Centered Fill)',
    'Split Stack (Streamer Top + Game Bottom)',
  ];

  static const List<String> _windowOptions = [
    '5 Minutes',
    '10 Minutes (Recommended)',
    '15 Minutes',
    '20 Minutes',
  ];

  static const List<String> _cooldownOptions = [
    'No Delay',
    '5 Minutes',
    '10 Minutes (Recommended)',
    '15 Minutes',
  ];

  static const List<String> _privacyOptions = [
    'Unlisted (Review First)',
    'Public (Instant Virality)',
    'Private',
  ];

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 960;
        if (isWide) {
          return Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SizedBox(
                  width: 396,
                  child: ListView(
                    children: _buildInspectorColumn(context),
                  ),
                ),
                const SizedBox(width: 20),
                Expanded(
                  child: ListView(
                    children: _buildCockpitColumn(context),
                  ),
                ),
              ],
            ),
          );
        }

        return ListView(
          padding: const EdgeInsets.all(20),
          children: [
            ..._buildCockpitColumn(context),
            const SizedBox(height: 16),
            ..._buildInspectorColumn(context),
          ],
        );
      },
    );
  }

  List<Widget> _buildInspectorColumn(BuildContext context) {
    return [
      _buildSourceCard(context),
      const SizedBox(height: 16),
      _buildTargetsCard(),
      const SizedBox(height: 16),
      _buildConfigCard(),
    ];
  }

  List<Widget> _buildCockpitColumn(BuildContext context) {
    return [
      _buildPipelineCockpitCard(),
      const SizedBox(height: 16),
      _buildTelemetryCard(),
      const SizedBox(height: 16),
      _buildRecentOutputsCard(),
    ];
  }

  Widget _buildSourceCard(BuildContext context) {
    final stream = controller.selectedStream;
    final hasStream = stream != null;
    final title = hasStream
        ? (stream['title'] ?? 'Untitled Stream').toString()
        : 'No stream targeted yet';
    final uploader = hasStream
        ? '${stream['uploader'] ?? 'Unknown'} • ${controller.formatViews(stream['view_count'])} views • ${stream['duration_str'] ?? '--:--'}'
        : 'Enter a topic to discover streams or paste a direct URL';

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Stream Source Target',
            subtitle: 'Discover trending streams or inspect a direct link',
            trailing: StatusPill(
              label: controller.inputMode == 0 ? 'Topic AI' : 'Direct URL',
              foreground: StudioPalette.indigo,
              background: StudioPalette.indigoSoft,
            ),
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.all(3),
            decoration: BoxDecoration(
              color: StudioPalette.bgMuted,
              borderRadius: BorderRadius.circular(9),
              border: Border.all(color: StudioPalette.border),
            ),
            child: Row(
              children: [
                Expanded(
                  child: _SegmentChoice(
                    label: 'AI Topic Search',
                    icon: Icons.travel_explore_rounded,
                    selected: controller.inputMode == 0,
                    onTap: () => controller.setInputMode(0),
                  ),
                ),
                Expanded(
                  child: _SegmentChoice(
                    label: 'Direct Stream URL',
                    icon: Icons.link_rounded,
                    selected: controller.inputMode == 1,
                    onTap: () => controller.setInputMode(1),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          if (controller.inputMode == 0)
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller.topicController,
                    enabled: !controller.isRunning,
                    style: const TextStyle(
                      fontSize: 13,
                      color: StudioPalette.ink,
                    ),
                    decoration: studioInputDecoration(
                      hintText: 'e.g. Gaming Highlights, Live Reactions...',
                      prefixIcon: Icons.search_rounded,
                      dense: true,
                    ),
                    onSubmitted: (_) => controller.searchTopic(),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  height: 38,
                  child: FilledButton(
                    onPressed: controller.isRunning || controller.isSearchingTopic
                        ? null
                        : controller.searchTopic,
                    style: FilledButton.styleFrom(
                      backgroundColor: StudioPalette.indigo,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(horizontal: 14),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                    child: controller.isSearchingTopic
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Colors.white,
                            ),
                          )
                        : const Text(
                            'Find',
                            style: TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                  ),
                ),
              ],
            )
          else
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller.urlController,
                    enabled: !controller.isRunning,
                    style: const TextStyle(
                      fontSize: 13,
                      color: StudioPalette.ink,
                    ),
                    decoration: studioInputDecoration(
                      hintText: 'https://www.youtube.com/watch?v=... or Twitch VOD',
                      prefixIcon: Icons.link_rounded,
                      dense: true,
                    ),
                    onSubmitted: (_) => controller.inspectDirectUrl(),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  height: 38,
                  child: OutlinedButton(
                    onPressed: controller.isRunning || controller.isSearchingTopic
                        ? null
                        : controller.inspectDirectUrl,
                    style: OutlinedButton.styleFrom(
                      foregroundColor: StudioPalette.indigo,
                      side: const BorderSide(color: StudioPalette.indigo),
                      padding: const EdgeInsets.symmetric(horizontal: 12),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                    child: controller.isSearchingTopic
                        ? const SizedBox(
                            width: 15,
                            height: 15,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text(
                            'Inspect',
                            style: TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                  ),
                ),
              ],
            ),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: hasStream
                  ? StudioPalette.indigoSoft.withValues(alpha: 0.45)
                  : StudioPalette.bgSubtle,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(
                color: hasStream
                    ? StudioPalette.indigo.withValues(alpha: 0.28)
                    : StudioPalette.border,
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: hasStream
                            ? StudioPalette.indigoSoft
                            : StudioPalette.bgMuted,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Icon(
                        hasStream
                            ? Icons.live_tv_rounded
                            : Icons.video_settings_rounded,
                        size: 18,
                        color: hasStream
                            ? StudioPalette.indigo
                            : StudioPalette.textMuted,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            title,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w700,
                              color: hasStream
                                  ? StudioPalette.ink
                                  : StudioPalette.textSecondary,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            uploader,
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
                  ],
                ),
                if (controller.topicSearchResults.length > 1) ...[
                  const SizedBox(height: 10),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      InkWell(
                        onTap: () => _showSwitchStreamDialog(context),
                        borderRadius: BorderRadius.circular(6),
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 8,
                            vertical: 4,
                          ),
                          decoration: BoxDecoration(
                            color: StudioPalette.bgSurface,
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(color: StudioPalette.border),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(
                                Icons.swap_horiz_rounded,
                                size: 14,
                                color: StudioPalette.indigo,
                              ),
                              const SizedBox(width: 4),
                              Text(
                                'Switch Stream (${controller.topicSearchResults.length})',
                                style: const TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w700,
                                  color: StudioPalette.indigo,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      TextButton(
                        onPressed: controller.clearSelectedStream,
                        style: TextButton.styleFrom(
                          padding: const EdgeInsets.symmetric(horizontal: 8),
                          minimumSize: const Size(0, 26),
                        ),
                        child: const Text(
                          'Clear',
                          style: TextStyle(
                            fontSize: 11,
                            color: StudioPalette.textSecondary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTargetsCard() {
    final ytTitle = controller.ytVerified
        ? (controller.channelInfo?['title'] ?? 'Verified Channel').toString()
        : 'Not Connected';
    final ytHandle = controller.ytVerified
        ? (controller.channelInfo?['custom_url'] ?? '').toString()
        : '';
    final igHandle = controller.igVerified
        ? '@${controller.instaInfo?['username'] ?? 'connected'}'
        : 'Not Connected';

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const StudioCardHeader(
            title: 'Publishing Targets',
            subtitle: 'Select platforms for automatic clip publishing',
          ),
          const SizedBox(height: 12),
          _TargetToggleTile(
            icon: Icons.play_circle_fill_rounded,
            iconColor: const Color(0xFFDC2626),
            title: 'YouTube Shorts',
            subtitle: controller.ytVerified
                ? '$ytTitle${ytHandle.isNotEmpty ? ' ($ytHandle)' : ''}'
                : 'Not Connected — setup in Connections & Keys',
            verified: controller.ytVerified,
            value: controller.uploadToYouTube,
            onChanged: controller.isRunning
                ? null
                : (v) => controller.setUploadTargets(yt: v),
            onSetupTap: controller.ytVerified
                ? null
                : () => controller.setActiveNav(3),
          ),
          const SizedBox(height: 8),
          _TargetToggleTile(
            icon: Icons.camera_alt_rounded,
            iconColor: StudioPalette.coral,
            title: 'Instagram Reels',
            subtitle: controller.igVerified
                ? igHandle
                : 'Optional • Not Connected',
            verified: controller.igVerified,
            value: controller.uploadToInstagram,
            onChanged: controller.isRunning
                ? null
                : (v) => controller.setUploadTargets(ig: v),
            onSetupTap: controller.igVerified
                ? null
                : () => controller.setActiveNav(3),
          ),
        ],
      ),
    );
  }

  Widget _buildConfigCard() {
    final enabled = !controller.isRunning;
    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const StudioCardHeader(
            title: 'Engine & Framing Settings',
            subtitle: '100% aspect-safe 9:16 rendering parameters',
          ),
          const SizedBox(height: 14),
          StudioDropdownField(
            label: 'AI Clipper Engine',
            value: controller.selectedClipperEngine,
            items: _engineOptions,
            enabled: enabled,
            onChanged: (v) => controller.updateConfig(engine: v),
          ),
          const SizedBox(height: 12),
          StudioDropdownField(
            label: 'Framing Layout (Zero Distortion)',
            value: controller.selectedTemplate,
            items: _templateOptions,
            enabled: enabled,
            onChanged: (v) => controller.updateConfig(template: v),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: StudioDropdownField(
                  label: 'Scan Window',
                  value: controller.selectedWindow,
                  items: _windowOptions,
                  enabled: enabled,
                  onChanged: (v) => controller.updateConfig(window: v),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: StudioDropdownField(
                  label: 'Upload Cooldown',
                  value: controller.selectedCooldown,
                  items: _cooldownOptions,
                  enabled: enabled,
                  onChanged: (v) => controller.updateConfig(cooldown: v),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          StudioDropdownField(
            label: 'YouTube Upload Privacy',
            value: controller.selectedPrivacy,
            items: _privacyOptions,
            enabled: enabled,
            onChanged: (v) => controller.updateConfig(privacy: v),
          ),
        ],
      ),
    );
  }

  Widget _buildPipelineCockpitCard() {
    final running = controller.isRunning;
    final dualTarget =
        controller.uploadToYouTube && controller.uploadToInstagram;
    final ctaLabel = running
        ? (controller.isStopping
            ? 'Stopping After Current Stage...'
            : 'Stop Autopilot')
        : (dualTarget
            ? 'Start Dual Autopilot (YT + Reels)'
            : 'Start Autopilot Loop');

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              StatusPill(
                label: running
                    ? 'CYCLE #${controller.activeCycle} RUNNING'
                    : 'ENGINE STANDBY',
                foreground:
                    running ? StudioPalette.coral : StudioPalette.textSecondary,
                background:
                    running ? StudioPalette.coralSoft : StudioPalette.bgMuted,
                dot: true,
              ),
              const Spacer(),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: StudioPalette.bgSubtle,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: StudioPalette.border),
                ),
                child: Text(
                  'Window: ${controller.activeWindow}',
                  style: const TextStyle(
                    fontFamily: 'Consolas',
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            height: 48,
            child: FilledButton.icon(
              onPressed: running
                  ? (controller.isStopping ? null : controller.stopAutopilot)
                  : controller.startAutopilot,
              icon: Icon(
                running
                    ? (controller.isStopping
                        ? Icons.hourglass_top_rounded
                        : Icons.stop_rounded)
                    : Icons.play_arrow_rounded,
                size: 22,
              ),
              label: Text(
                ctaLabel,
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 0.2,
                ),
              ),
              style: FilledButton.styleFrom(
                backgroundColor:
                    running ? StudioPalette.crimson : StudioPalette.indigo,
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(10),
                ),
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: Text(
                  controller.statusText,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w600,
                    color: StudioPalette.ink,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Text(
                '${(controller.progressValue * 100).toInt()}%',
                style: const TextStyle(
                  fontFamily: 'Consolas',
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: StudioPalette.indigo,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: controller.progressValue.clamp(0.0, 1.0),
              backgroundColor: StudioPalette.bgMuted,
              valueColor: AlwaysStoppedAnimation<Color>(
                running ? StudioPalette.indigo : StudioPalette.borderStrong,
              ),
              minHeight: 7,
            ),
          ),
          const SizedBox(height: 18),
          _buildPipelineStepper(),
          if (controller.cooldownRemaining > 0) ...[
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              decoration: BoxDecoration(
                color: StudioPalette.amberSoft,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: StudioPalette.amber.withValues(alpha: 0.3),
                ),
              ),
              child: Row(
                children: [
                  const Icon(
                    Icons.timer_outlined,
                    size: 16,
                    color: StudioPalette.amber,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Upload cooldown active: ${controller.cooldownRemaining}s / ${controller.cooldownTotal}s before Cycle #${controller.activeCycle + 1}',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: StudioPalette.ink,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildPipelineStepper() {
    const steps = [
      ('Slice', Icons.download_rounded),
      ('Whisper', Icons.graphic_eq_rounded),
      ('Hook AI', Icons.bolt_rounded),
      ('9:16 Render', Icons.movie_creation_outlined),
      ('YT Short', Icons.play_circle_outline_rounded),
      ('Insta Reel', Icons.camera_alt_outlined),
    ];

    return Row(
      children: List.generate(steps.length, (idx) {
        final stepNum = idx + 1;
        final isActive = controller.pipelineStep == stepNum;
        final isDone = controller.pipelineStep > stepNum;
        final color = isDone
            ? StudioPalette.emerald
            : (isActive
                ? (stepNum == 6 ? StudioPalette.coral : StudioPalette.indigo)
                : StudioPalette.textMuted);
        final bg = isDone
            ? StudioPalette.emeraldSoft
            : (isActive
                ? (stepNum == 6
                    ? StudioPalette.coralSoft
                    : StudioPalette.indigoSoft)
                : StudioPalette.bgSubtle);

        return Expanded(
          child: Column(
            children: [
              Container(
                width: 30,
                height: 30,
                decoration: BoxDecoration(
                  color: bg,
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: isActive || isDone ? color : StudioPalette.border,
                    width: isActive ? 1.8 : 1,
                  ),
                ),
                child: Icon(
                  isDone ? Icons.check_rounded : steps[idx].$2,
                  size: 14,
                  color: color,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                steps[idx].$1,
                textAlign: TextAlign.center,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 10.5,
                  fontWeight:
                      isActive || isDone ? FontWeight.w700 : FontWeight.w500,
                  color: isActive || isDone
                      ? StudioPalette.ink
                      : StudioPalette.textSecondary,
                ),
              ),
            ],
          ),
        );
      }),
    );
  }

  Widget _buildTelemetryCard() {
    final hasLive = controller.hasLiveViralDetection;
    final ytPublished =
        controller.clips.where((c) => c['youtube_url'] != null).length;
    final igPublished = controller.clips
        .where(
            (c) => c['instagram_url'] != null || c['instagram_post_id'] != null)
        .length;

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Live Highlight & Audio Telemetry',
            subtitle: hasLive
                ? 'Hook packaging and RMS audio energy for current detection'
                : 'Metrics populate automatically when a highlight is scored',
            trailing: StatusPill(
              label: hasLive ? controller.hookFormula : 'Idle',
              foreground:
                  hasLive ? StudioPalette.coral : StudioPalette.textSecondary,
              background:
                  hasLive ? StudioPalette.coralSoft : StudioPalette.bgMuted,
            ),
          ),
          const SizedBox(height: 16),
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              SizedBox(
                width: 86,
                height: 86,
                child: CustomPaint(
                  painter: ScoreGaugePainter(
                    score: controller.viralityScore,
                    active: hasLive,
                  ),
                  child: Center(
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Text(
                          hasLive
                              ? '${controller.viralityScore.toInt()}'
                              : '--',
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: StudioPalette.ink,
                          ),
                        ),
                        const Text(
                          '/100',
                          style: TextStyle(
                            fontSize: 10,
                            color: StudioPalette.textSecondary,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 18),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 10,
                      ),
                      decoration: BoxDecoration(
                        color: StudioPalette.bgSubtle,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: StudioPalette.border),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'PACKAGED CLIP TITLE',
                            style: TextStyle(
                              fontSize: 9.5,
                              fontWeight: FontWeight.w700,
                              letterSpacing: 0.6,
                              color: StudioPalette.textSecondary,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            controller.previewTitle,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              fontSize: 12.5,
                              fontWeight:
                                  hasLive ? FontWeight.w700 : FontWeight.w500,
                              color: hasLive
                                  ? StudioPalette.ink
                                  : StudioPalette.textSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'Audio Energy Peak',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: StudioPalette.textSecondary,
                          ),
                        ),
                        Text(
                          hasLive
                              ? '${controller.audioEnergy.toInt()}%'
                              : '0%',
                          style: const TextStyle(
                            fontFamily: 'Consolas',
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: StudioPalette.indigo,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    SizedBox(
                      height: 28,
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: List.generate(32, (i) {
                          final level = hasLive
                              ? ((math.sin(i * 0.45) * 0.35 + 0.65) *
                                      (controller.audioEnergy / 100.0))
                                  .clamp(0.18, 1.0)
                              : 0.22;
                          return Expanded(
                            child: Container(
                              margin:
                                  const EdgeInsets.symmetric(horizontal: 1.5),
                              height: 28 * level,
                              decoration: BoxDecoration(
                                color: hasLive
                                    ? null
                                    : StudioPalette.border,
                                gradient: hasLive
                                    ? const LinearGradient(
                                        colors: [
                                          StudioPalette.indigo,
                                          StudioPalette.coral,
                                        ],
                                        begin: Alignment.bottomCenter,
                                        end: Alignment.topCenter,
                                      )
                                    : null,
                                borderRadius: BorderRadius.circular(2),
                              ),
                            ),
                          );
                        }),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const Divider(height: 24, color: StudioPalette.border),
          Row(
            children: [
              _MiniMetricTile(
                label: 'Library Clips',
                value: '${controller.clips.length}',
                icon: Icons.video_library_outlined,
              ),
              const SizedBox(width: 12),
              _MiniMetricTile(
                label: 'YouTube Live',
                value: '$ytPublished',
                icon: Icons.play_circle_outline_rounded,
              ),
              const SizedBox(width: 12),
              _MiniMetricTile(
                label: 'Reels Live',
                value: '$igPublished',
                icon: Icons.camera_alt_outlined,
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildRecentOutputsCard() {
    final recent = controller.clips.take(4).toList();
    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Recent Outputs',
            subtitle: 'Latest generated 9:16 vertical clips',
            trailing: TextButton(
              onPressed: () => controller.setActiveNav(2),
              child: const Text(
                'Open Media Vault',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: StudioPalette.indigo,
                ),
              ),
            ),
          ),
          const SizedBox(height: 10),
          if (recent.isEmpty)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(vertical: 24),
              decoration: BoxDecoration(
                color: StudioPalette.bgSubtle,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: StudioPalette.border),
              ),
              child: const Column(
                children: [
                  Icon(
                    Icons.movie_creation_outlined,
                    size: 30,
                    color: StudioPalette.textMuted,
                  ),
                  SizedBox(height: 8),
                  Text(
                    'No clips generated yet. Start Autopilot to populate outputs.',
                    style: TextStyle(
                      fontSize: 12,
                      color: StudioPalette.textSecondary,
                    ),
                  ),
                ],
              ),
            )
          else
            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: recent.length,
              separatorBuilder: (_, _) => const SizedBox(height: 8),
              itemBuilder: (context, idx) {
                final clip = recent[idx];
                final title = (clip['title'] ?? 'Untitled Clip').toString();
                final hasYt = clip['youtube_url'] != null;
                final hasIg = clip['instagram_url'] != null ||
                    clip['instagram_post_id'] != null;
                final videoFile = clip['video_file']?.toString();
                final mp4Path = videoFile != null
                    ? '${controller.paths.outputsDir}\\$videoFile'
                    : null;

                return Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 10,
                  ),
                  decoration: BoxDecoration(
                    color: StudioPalette.bgSubtle,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: StudioPalette.border),
                  ),
                  child: Row(
                    children: [
                      InkWell(
                        onTap: mp4Path != null
                            ? () => controller.playVideo(mp4Path)
                            : null,
                        borderRadius: BorderRadius.circular(8),
                        child: Container(
                          width: 34,
                          height: 34,
                          decoration: BoxDecoration(
                            color: StudioPalette.indigoSoft,
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: const Icon(
                            Icons.play_arrow_rounded,
                            color: StudioPalette.indigo,
                            size: 20,
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              title,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                                color: StudioPalette.ink,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Wrap(
                              spacing: 6,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                if (hasYt)
                                  InkWell(
                                    onTap: () => controller.openUrlInBrowser(
                                      clip['youtube_url'].toString(),
                                    ),
                                    child: const StatusPill(
                                      label: 'YT Short',
                                      foreground: StudioPalette.emerald,
                                      background: StudioPalette.emeraldSoft,
                                    ),
                                  ),
                                if (hasIg)
                                  InkWell(
                                    onTap: clip['instagram_url'] != null
                                        ? () => controller.openUrlInBrowser(
                                              clip['instagram_url'].toString(),
                                            )
                                        : null,
                                    child: const StatusPill(
                                      label: 'Insta Reel',
                                      foreground: StudioPalette.coral,
                                      background: StudioPalette.coralSoft,
                                    ),
                                  ),
                                if (!hasYt && !hasIg)
                                  const StatusPill(
                                    label: 'Saved Locally',
                                    foreground: StudioPalette.amber,
                                    background: StudioPalette.amberSoft,
                                  ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      if (mp4Path != null)
                        IconButton(
                          tooltip: 'Reveal in Explorer',
                          icon: const Icon(
                            Icons.folder_open_outlined,
                            size: 18,
                            color: StudioPalette.textSecondary,
                          ),
                          onPressed: () =>
                              controller.openFileExplorer(mp4Path),
                        ),
                    ],
                  ),
                );
              },
            ),
        ],
      ),
    );
  }

  void _showSwitchStreamDialog(BuildContext context) {
    final results = controller.topicSearchResults;
    if (results.isEmpty) return;

    showDialog<void>(
      context: context,
      builder: (ctx) {
        return AlertDialog(
          backgroundColor: StudioPalette.bgSurface,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
            side: const BorderSide(color: StudioPalette.border),
          ),
          title: const Text(
            'Select Stream Source',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: StudioPalette.ink,
            ),
          ),
          content: SizedBox(
            width: 500,
            child: ListView.separated(
              shrinkWrap: true,
              itemCount: results.length,
              separatorBuilder: (_, _) =>
                  const Divider(height: 1, color: StudioPalette.border),
              itemBuilder: (context, idx) {
                final vid = results[idx];
                final isSelected =
                    controller.selectedStream?['id'] == vid['id'];
                return ListTile(
                  contentPadding: const EdgeInsets.symmetric(vertical: 4),
                  leading: CircleAvatar(
                    radius: 16,
                    backgroundColor: isSelected
                        ? StudioPalette.indigoSoft
                        : StudioPalette.bgMuted,
                    child: Text(
                      '#${idx + 1}',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: isSelected
                            ? StudioPalette.indigo
                            : StudioPalette.textSecondary,
                      ),
                    ),
                  ),
                  title: Text(
                    (vid['title'] ?? '').toString(),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: isSelected
                          ? StudioPalette.indigo
                          : StudioPalette.ink,
                    ),
                  ),
                  subtitle: Text(
                    '${vid['uploader']} • ${controller.formatViews(vid['view_count'])} views • ${vid['duration_str'] ?? ''}',
                    style: const TextStyle(
                      fontSize: 11.5,
                      color: StudioPalette.textSecondary,
                    ),
                  ),
                  trailing: isSelected
                      ? const Icon(
                          Icons.check_circle_rounded,
                          color: StudioPalette.indigo,
                          size: 18,
                        )
                      : null,
                  onTap: () {
                    controller.selectStream(vid);
                    Navigator.of(ctx).pop();
                  },
                );
              },
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Close'),
            ),
          ],
        );
      },
    );
  }
}

class _SegmentChoice extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback onTap;

  const _SegmentChoice({
    required this.label,
    required this.icon,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 140),
        padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 8),
        decoration: BoxDecoration(
          color: selected ? StudioPalette.bgSurface : Colors.transparent,
          borderRadius: BorderRadius.circular(7),
          border: selected
              ? Border.all(color: StudioPalette.border)
              : Border.all(color: Colors.transparent),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              icon,
              size: 14,
              color: selected
                  ? StudioPalette.indigo
                  : StudioPalette.textSecondary,
            ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
                  color: selected
                      ? StudioPalette.ink
                      : StudioPalette.textSecondary,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _TargetToggleTile extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final String title;
  final String subtitle;
  final bool verified;
  final bool value;
  final ValueChanged<bool>? onChanged;
  final VoidCallback? onSetupTap;

  const _TargetToggleTile({
    required this.icon,
    required this.iconColor,
    required this.title,
    required this.subtitle,
    required this.verified,
    required this.value,
    required this.onChanged,
    this.onSetupTap,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: StudioPalette.bgSubtle,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: StudioPalette.border),
      ),
      child: Row(
        children: [
          Icon(icon, size: 20, color: iconColor),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w700,
                        color: StudioPalette.ink,
                      ),
                    ),
                    const SizedBox(width: 6),
                    if (verified)
                      const Icon(
                        Icons.verified_rounded,
                        size: 14,
                        color: StudioPalette.emerald,
                      ),
                  ],
                ),
                const SizedBox(height: 1),
                Text(
                  subtitle,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 11,
                    color: verified
                        ? StudioPalette.emerald
                        : StudioPalette.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          if (onSetupTap != null)
            TextButton(
              onPressed: onSetupTap,
              style: TextButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 8),
                minimumSize: const Size(0, 28),
              ),
              child: const Text(
                'Setup',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w700,
                  color: StudioPalette.indigo,
                ),
              ),
            ),
          Switch(value: value, onChanged: onChanged),
        ],
      ),
    );
  }
}

class _MiniMetricTile extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;

  const _MiniMetricTile({
    required this.label,
    required this.value,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          color: StudioPalette.bgSubtle,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: StudioPalette.border),
        ),
        child: Row(
          children: [
            Icon(icon, size: 17, color: StudioPalette.indigo),
            const SizedBox(width: 8),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  value,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    color: StudioPalette.ink,
                  ),
                ),
                Text(
                  label,
                  style: const TextStyle(
                    fontSize: 10.5,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
