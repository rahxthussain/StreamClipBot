import 'package:flutter/material.dart';
import '../state/studio_controller.dart';
import '../theme/studio_theme.dart';

class MediaVaultView extends StatefulWidget {
  final StudioController controller;

  const MediaVaultView({super.key, required this.controller});

  @override
  State<MediaVaultView> createState() => _MediaVaultViewState();
}

class _MediaVaultViewState extends State<MediaVaultView> {
  String _filter = 'ALL'; // ALL, PUBLISHED, PENDING

  @override
  Widget build(BuildContext context) {
    final allClips = widget.controller.clips;
    final filtered = allClips.where((c) {
      final hasYt = c['youtube_url'] != null;
      final hasIg =
          c['instagram_url'] != null || c['instagram_post_id'] != null;
      if (_filter == 'PUBLISHED') return hasYt || hasIg;
      if (_filter == 'PENDING') return !hasYt && !hasIg;
      return true;
    }).toList();

    return Padding(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              _FilterChipButton(
                label: 'All (${allClips.length})',
                selected: _filter == 'ALL',
                onTap: () => setState(() => _filter = 'ALL'),
              ),
              const SizedBox(width: 8),
              _FilterChipButton(
                label: 'Published',
                selected: _filter == 'PUBLISHED',
                onTap: () => setState(() => _filter = 'PUBLISHED'),
              ),
              const SizedBox(width: 8),
              _FilterChipButton(
                label: 'Pending Upload',
                selected: _filter == 'PENDING',
                onTap: () => setState(() => _filter = 'PENDING'),
              ),
              const Spacer(),
              OutlinedButton.icon(
                onPressed: widget.controller.refreshingClips
                    ? null
                    : widget.controller.refreshClips,
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: const Text('Refresh'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.ink,
                  side: const BorderSide(color: StudioPalette.borderStrong),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              FilledButton.icon(
                onPressed: widget.controller.openOutputsFolder,
                icon: const Icon(Icons.folder_open_rounded, size: 16),
                label: const Text('Open Outputs'),
                style: FilledButton.styleFrom(
                  backgroundColor: StudioPalette.indigo,
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (filtered.isEmpty)
            Expanded(
              child: StudioCard(
                child: Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Container(
                        width: 56,
                        height: 56,
                        decoration: BoxDecoration(
                          color: StudioPalette.bgMuted,
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: const Icon(
                          Icons.video_library_outlined,
                          size: 28,
                          color: StudioPalette.textMuted,
                        ),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        allClips.isEmpty
                            ? 'No clips generated yet'
                            : 'No clips match "$_filter" filter',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: StudioPalette.ink,
                        ),
                      ),
                      const SizedBox(height: 6),
                      const Text(
                        'Run Autopilot Studio or inspect a stream URL to generate 9:16 vertical shorts.',
                        style: TextStyle(
                          fontSize: 12.5,
                          color: StudioPalette.textSecondary,
                        ),
                      ),
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: () => widget.controller.setActiveNav(0),
                        style: FilledButton.styleFrom(
                          backgroundColor: StudioPalette.indigo,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(8),
                          ),
                        ),
                        child: const Text('Go to Autopilot Studio'),
                      ),
                    ],
                  ),
                ),
              ),
            )
          else
            Expanded(
              child: LayoutBuilder(
                builder: (context, constraints) {
                  int cols = 1;
                  if (constraints.maxWidth >= 1120) {
                    cols = 3;
                  } else if (constraints.maxWidth >= 700) {
                    cols = 2;
                  }

                  return GridView.builder(
                    gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: cols,
                      crossAxisSpacing: 16,
                      mainAxisSpacing: 16,
                      mainAxisExtent: 214,
                    ),
                    itemCount: filtered.length,
                    itemBuilder: (context, idx) {
                      return _ClipVaultCard(
                        clip: filtered[idx],
                        controller: widget.controller,
                      );
                    },
                  );
                },
              ),
            ),
        ],
      ),
    );
  }
}

class _FilterChipButton extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _FilterChipButton({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: selected ? StudioPalette.indigoSoft : StudioPalette.bgSurface,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(
            color: selected ? StudioPalette.indigo : StudioPalette.border,
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: selected ? StudioPalette.indigo : StudioPalette.textSecondary,
          ),
        ),
      ),
    );
  }
}

class _ClipVaultCard extends StatelessWidget {
  final Map<String, dynamic> clip;
  final StudioController controller;

  const _ClipVaultCard({
    required this.clip,
    required this.controller,
  });

  @override
  Widget build(BuildContext context) {
    final clipId = (clip['id'] ?? '').toString();
    final title = (clip['title'] ?? 'Untitled Short').toString();
    final dur = clip['duration'] ?? 30;
    final layoutMode = (clip['layout_mode'] ?? '9:16').toString();
    final vScore = clip['viral_score'] ?? '--';
    final hasYt = clip['youtube_url'] != null;
    final hasIg =
        clip['instagram_url'] != null || clip['instagram_post_id'] != null;
    final videoFile = clip['video_file']?.toString();
    final mp4Path = videoFile != null
        ? '${controller.paths.outputsDir}\\$videoFile'
        : null;
    final isUploading = controller.uploadingClipId == clipId;

    return StudioCard(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              StatusPill(
                label: 'SCORE $vScore/100',
                foreground: StudioPalette.indigo,
                background: StudioPalette.indigoSoft,
              ),
              const Spacer(),
              if (hasYt) ...[
                InkWell(
                  onTap: () => controller.openUrlInBrowser(
                    clip['youtube_url'].toString(),
                  ),
                  child: const StatusPill(
                    label: 'YouTube',
                    foreground: StudioPalette.emerald,
                    background: StudioPalette.emeraldSoft,
                  ),
                ),
                const SizedBox(width: 6),
              ],
              if (hasIg)
                InkWell(
                  onTap: clip['instagram_url'] != null
                      ? () => controller.openUrlInBrowser(
                            clip['instagram_url'].toString(),
                          )
                      : null,
                  child: const StatusPill(
                    label: 'Reels',
                    foreground: StudioPalette.coral,
                    background: StudioPalette.coralSoft,
                  ),
                ),
              if (!hasYt && !hasIg)
                const StatusPill(
                  label: 'Local Only',
                  foreground: StudioPalette.amber,
                  background: StudioPalette.amberSoft,
                ),
            ],
          ),
          const SizedBox(height: 12),
          Expanded(
            child: Text(
              title,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                fontSize: 13.5,
                fontWeight: FontWeight.w700,
                height: 1.35,
                color: StudioPalette.ink,
              ),
            ),
          ),
          Text(
            '${dur}s • 1080x1920 • $layoutMode',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 11,
              color: StudioPalette.textSecondary,
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              if (mp4Path != null) ...[
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => controller.playVideo(mp4Path),
                    icon: const Icon(Icons.play_arrow_rounded, size: 17),
                    label: const Text('Play'),
                    style: FilledButton.styleFrom(
                      backgroundColor: StudioPalette.indigo,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 9),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                  ),
                ),
                if (!hasYt || !hasIg) ...[
                  const SizedBox(width: 8),
                  OutlinedButton.icon(
                    onPressed: isUploading || clipId.isEmpty
                        ? null
                        : () => controller.uploadClipDirect(clipId),
                    icon: isUploading
                        ? const SizedBox(
                            width: 14,
                            height: 14,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.cloud_upload_outlined, size: 16),
                    label: Text(isUploading ? 'Posting' : 'Upload'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: StudioPalette.coral,
                      side: const BorderSide(color: StudioPalette.coral),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 11,
                        vertical: 9,
                      ),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                  ),
                ],
                const SizedBox(width: 6),
                IconButton(
                  tooltip: 'Reveal in Explorer',
                  onPressed: () => controller.openFileExplorer(mp4Path),
                  icon: const Icon(
                    Icons.folder_open_outlined,
                    size: 18,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }
}
