import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../state/studio_controller.dart';
import '../theme/studio_theme.dart';

class LiveConsoleView extends StatelessWidget {
  final StudioController controller;

  const LiveConsoleView({super.key, required this.controller});

  static const _filters = [
    'ALL',
    'INFO',
    'VIRAL',
    'UPLOAD',
    'SUCCESS',
    'WARN',
    'ERROR',
  ];

  Color _levelColor(String level) {
    switch (level) {
      case 'VIRAL':
        return const Color(0xFFFB923C);
      case 'UPLOAD':
        return const Color(0xFF818CF8);
      case 'SUCCESS':
        return const Color(0xFF34D399);
      case 'WARN':
        return const Color(0xFFFBBF24);
      case 'ERROR':
        return const Color(0xFFF87171);
      default:
        return StudioPalette.stoneMuted;
    }
  }

  @override
  Widget build(BuildContext context) {
    final filtered = controller.logFilter == 'ALL'
        ? controller.logs
        : controller.logs
            .where((l) => l['level'] == controller.logFilter)
            .toList();

    return Padding(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          StudioCard(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              children: [
                Expanded(
                  child: SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: _filters.map((lvl) {
                        final selected = controller.logFilter == lvl;
                        return Padding(
                          padding: const EdgeInsets.only(right: 6),
                          child: InkWell(
                            onTap: () => controller.setLogFilter(lvl),
                            borderRadius: BorderRadius.circular(7),
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 5,
                              ),
                              decoration: BoxDecoration(
                                color: selected
                                    ? StudioPalette.indigoSoft
                                    : StudioPalette.bgSubtle,
                                borderRadius: BorderRadius.circular(7),
                                border: Border.all(
                                  color: selected
                                      ? StudioPalette.indigo
                                      : StudioPalette.border,
                                ),
                              ),
                              child: Text(
                                lvl,
                                style: TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w700,
                                  color: selected
                                      ? StudioPalette.indigo
                                      : StudioPalette.textSecondary,
                                ),
                              ),
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Checkbox(
                  value: controller.autoScrollLogs,
                  onChanged: (v) => controller.setAutoScrollLogs(v ?? true),
                ),
                const Text(
                  'Auto-scroll',
                  style: TextStyle(
                    fontSize: 12,
                    color: StudioPalette.textSecondary,
                  ),
                ),
                const SizedBox(width: 12),
                OutlinedButton.icon(
                  onPressed: filtered.isEmpty
                      ? null
                      : () async {
                          final text = filtered
                              .map((l) =>
                                  '[${l['time']}] [${l['level']}] ${l['message']}')
                              .join('\n');
                          await Clipboard.setData(ClipboardData(text: text));
                          if (!context.mounted) return;
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Copied console output to clipboard.'),
                            ),
                          );
                        },
                  icon: const Icon(Icons.copy_rounded, size: 15),
                  label: const Text('Copy'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: StudioPalette.ink,
                    side: const BorderSide(color: StudioPalette.borderStrong),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 8,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                OutlinedButton(
                  onPressed: controller.clearLogs,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: StudioPalette.textSecondary,
                    side: const BorderSide(color: StudioPalette.border),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 8,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                  child: const Text('Clear'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          Expanded(
            child: Container(
              decoration: BoxDecoration(
                color: StudioPalette.stoneTerminal,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: StudioPalette.stoneBorder),
              ),
              child: Column(
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 16,
                      vertical: 10,
                    ),
                    decoration: const BoxDecoration(
                      color: StudioPalette.stoneHeader,
                      borderRadius:
                          BorderRadius.vertical(top: Radius.circular(11)),
                      border: Border(
                        bottom: BorderSide(color: StudioPalette.stoneBorder),
                      ),
                    ),
                    child: Row(
                      children: [
                        const Icon(
                          Icons.terminal_rounded,
                          size: 15,
                          color: StudioPalette.stoneMuted,
                        ),
                        const SizedBox(width: 8),
                        const Text(
                          'cli_worker.py stdout stream',
                          style: TextStyle(
                            fontFamily: 'Consolas',
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: StudioPalette.stoneText,
                          ),
                        ),
                        const Spacer(),
                        Text(
                          '${filtered.length} entries',
                          style: const TextStyle(
                            fontFamily: 'Consolas',
                            fontSize: 11,
                            color: StudioPalette.stoneMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Expanded(
                    child: filtered.isEmpty
                        ? const Center(
                            child: Text(
                              'No log entries for selected filter.',
                              style: TextStyle(
                                fontFamily: 'Consolas',
                                fontSize: 12,
                                color: StudioPalette.stoneMuted,
                              ),
                            ),
                          )
                        : ListView.builder(
                            controller: controller.logScrollController,
                            padding: const EdgeInsets.all(14),
                            itemCount: filtered.length,
                            itemBuilder: (context, idx) {
                              final entry = filtered[idx];
                              final time = entry['time'] ?? '';
                              final level = entry['level'] ?? 'INFO';
                              final msg = entry['message'] ?? '';
                              final color = _levelColor(level);

                              return Padding(
                                padding:
                                    const EdgeInsets.symmetric(vertical: 2.5),
                                child: Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      '[$time]',
                                      style: const TextStyle(
                                        fontFamily: 'Consolas',
                                        fontSize: 11.5,
                                        color: StudioPalette.stoneMuted,
                                      ),
                                    ),
                                    const SizedBox(width: 8),
                                    Container(
                                      width: 66,
                                      padding: const EdgeInsets.symmetric(
                                        horizontal: 4,
                                        vertical: 1,
                                      ),
                                      decoration: BoxDecoration(
                                        color: color.withValues(alpha: 0.14),
                                        borderRadius: BorderRadius.circular(4),
                                      ),
                                      child: Text(
                                        level,
                                        textAlign: TextAlign.center,
                                        style: TextStyle(
                                          fontFamily: 'Consolas',
                                          fontSize: 10.5,
                                          fontWeight: FontWeight.w700,
                                          color: color,
                                        ),
                                      ),
                                    ),
                                    const SizedBox(width: 10),
                                    Expanded(
                                      child: SelectableText(
                                        msg,
                                        style: TextStyle(
                                          fontFamily: 'Consolas',
                                          fontSize: 12,
                                          height: 1.4,
                                          color: level == 'INFO' || level == 'RAW'
                                              ? StudioPalette.stoneText
                                              : color,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                              );
                            },
                          ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
