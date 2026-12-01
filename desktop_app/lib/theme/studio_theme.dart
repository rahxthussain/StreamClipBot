import 'dart:math' as math;
import 'package:flutter/material.dart';

/// Volt Dark Studio design tokens (Obsidian Carbon, Emerald & Volt-Lime) matched to the app icon.
class StudioPalette {
  StudioPalette._();

  static const Color bgCanvas = Color(0xFF0A0E0B);
  static const Color bgSurface = Color(0xFF131B15);
  static const Color bgRail = Color(0xFF0F1511);
  static const Color bgSubtle = Color(0xFF18221B);
  static const Color bgMuted = Color(0xFF1F2C22);

  static const Color border = Color(0xFF27372B);
  static const Color borderStrong = Color(0xFF374D3C);

  static const Color ink = Color(0xFFF1F6F2);
  static const Color textSecondary = Color(0xFFA4B5A7);
  static const Color textMuted = Color(0xFF708274);

  // Primary Studio Green & Volt Lime Highlights (from S-ribbon & play icon)
  static const Color indigo = Color(0xFF16A34A);
  static const Color indigoHover = Color(0xFF15803D);
  static const Color indigoSoft = Color(0xFF132B1B);
  static const Color voltLime = Color(0xFF84CC16);

  // Secondary Deep Teal-Emerald Accent (readable both on dark pills and with white CTA text)
  static const Color coral = Color(0xFF0F766E);
  static const Color coralSoft = Color(0xFF102926);

  static const Color emerald = Color(0xFF22C55E);
  static const Color emeraldSoft = Color(0xFF11291B);

  static const Color amber = Color(0xFFF59E0B);
  static const Color amberSoft = Color(0xFF2B200B);

  static const Color crimson = Color(0xFFDC2626);
  static const Color crimsonSoft = Color(0xFF2B1214);

  static const Color stoneTerminal = Color(0xFF070B08);
  static const Color stoneHeader = Color(0xFF121914);
  static const Color stoneBorder = Color(0xFF223026);
  static const Color stoneText = Color(0xFFF1F6F2);
  static const Color stoneMuted = Color(0xFF8CA090);
}

ThemeData buildStudioTheme() {
  const colorScheme = ColorScheme.dark(
    primary: StudioPalette.indigo,
    onPrimary: Colors.white,
    secondary: StudioPalette.coral,
    onSecondary: Colors.white,
    surface: StudioPalette.bgSurface,
    onSurface: StudioPalette.ink,
    error: StudioPalette.crimson,
    onError: Colors.white,
    outline: StudioPalette.border,
  );

  return ThemeData(
    brightness: Brightness.dark,
    useMaterial3: true,
    scaffoldBackgroundColor: StudioPalette.bgCanvas,
    fontFamily: 'Segoe UI',
    colorScheme: colorScheme,
    dividerColor: StudioPalette.border,
    cardColor: StudioPalette.bgSurface,
    snackBarTheme: SnackBarThemeData(
      backgroundColor: StudioPalette.stoneTerminal,
      contentTextStyle: const TextStyle(
        fontFamily: 'Segoe UI',
        fontSize: 12.5,
        color: StudioPalette.stoneText,
      ),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      behavior: SnackBarBehavior.floating,
    ),
    checkboxTheme: CheckboxThemeData(
      fillColor: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return StudioPalette.indigo;
        }
        return Colors.transparent;
      }),
      checkColor: WidgetStateProperty.all(Colors.white),
      side: const BorderSide(color: StudioPalette.borderStrong, width: 1.4),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
    ),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return Colors.white;
        }
        return StudioPalette.textMuted;
      }),
      trackColor: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return StudioPalette.indigo;
        }
        return StudioPalette.bgMuted;
      }),
      trackOutlineColor: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return StudioPalette.indigo;
        }
        return StudioPalette.borderStrong;
      }),
    ),
  );
}

BoxDecoration studioCardDecoration({
  Color color = StudioPalette.bgSurface,
  Color borderColor = StudioPalette.border,
  double radius = 12,
  bool elevated = true,
}) {
  return BoxDecoration(
    color: color,
    borderRadius: BorderRadius.circular(radius),
    border: Border.all(color: borderColor, width: 1),
    boxShadow: elevated
        ? [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.28),
              blurRadius: 14,
              offset: const Offset(0, 4),
            ),
          ]
        : null,
  );
}

class StudioCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color color;
  final Color borderColor;

  const StudioCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(18),
    this.color = StudioPalette.bgSurface,
    this.borderColor = StudioPalette.border,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: studioCardDecoration(color: color, borderColor: borderColor),
      child: child,
    );
  }
}

class StatusPill extends StatelessWidget {
  final String label;
  final Color foreground;
  final Color background;
  final Color? borderColor;
  final IconData? icon;
  final bool dot;

  const StatusPill({
    super.key,
    required this.label,
    required this.foreground,
    required this.background,
    this.borderColor,
    this.icon,
    this.dot = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: borderColor ?? foreground.withValues(alpha: 0.2),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (dot) ...[
            Container(
              width: 7,
              height: 7,
              decoration: BoxDecoration(
                color: foreground,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 6),
          ] else if (icon != null) ...[
            Icon(icon, size: 13, color: foreground),
            const SizedBox(width: 5),
          ],
          Text(
            label,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: foreground,
              letterSpacing: 0.1,
            ),
          ),
        ],
      ),
    );
  }
}

class StudioCardHeader extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget? trailing;

  const StudioCardHeader({
    super.key,
    required this.title,
    this.subtitle,
    this.trailing,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: StudioPalette.ink,
                ),
              ),
              if (subtitle != null) ...[
                const SizedBox(height: 2),
                Text(
                  subtitle!,
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ],
            ],
          ),
        ),
        ?trailing,
      ],
    );
  }
}

class StudioDropdownField extends StatelessWidget {
  final String label;
  final String value;
  final List<String> items;
  final bool enabled;
  final ValueChanged<String?> onChanged;

  const StudioDropdownField({
    super.key,
    required this.label,
    required this.value,
    required this.items,
    required this.onChanged,
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    final safeValue = items.contains(value) ? value : items.first;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 11.5,
            fontWeight: FontWeight.w600,
            color: StudioPalette.textSecondary,
          ),
        ),
        const SizedBox(height: 6),
        Container(
          height: 38,
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            color: enabled ? StudioPalette.bgSurface : StudioPalette.bgMuted,
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: StudioPalette.border),
          ),
          child: DropdownButtonHideUnderline(
            child: DropdownButton<String>(
              value: safeValue,
              isExpanded: true,
              dropdownColor: StudioPalette.bgSurface,
              borderRadius: BorderRadius.circular(10),
              icon: const Icon(
                Icons.keyboard_arrow_down_rounded,
                color: StudioPalette.textSecondary,
                size: 18,
              ),
              style: TextStyle(
                fontFamily: 'Segoe UI',
                fontSize: 12.5,
                fontWeight: FontWeight.w600,
                color: enabled ? StudioPalette.ink : StudioPalette.textMuted,
              ),
              items: items
                  .map(
                    (it) => DropdownMenuItem<String>(
                      value: it,
                      child: Text(it, overflow: TextOverflow.ellipsis),
                    ),
                  )
                  .toList(),
              onChanged: enabled ? onChanged : null,
            ),
          ),
        ),
      ],
    );
  }
}

InputDecoration studioInputDecoration({
  required String hintText,
  IconData? prefixIcon,
  Widget? suffixIcon,
  bool dense = false,
}) {
  return InputDecoration(
    filled: true,
    fillColor: StudioPalette.bgSubtle,
    hintText: hintText,
    hintStyle: const TextStyle(
      fontSize: 12.5,
      color: StudioPalette.textMuted,
    ),
    prefixIcon: prefixIcon != null
        ? Icon(prefixIcon, size: 18, color: StudioPalette.textSecondary)
        : null,
    suffixIcon: suffixIcon,
    isDense: dense,
    contentPadding: EdgeInsets.symmetric(
      horizontal: 12,
      vertical: dense ? 10 : 12,
    ),
    border: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: StudioPalette.border),
    ),
    enabledBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: StudioPalette.border),
    ),
    focusedBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: StudioPalette.indigo, width: 1.5),
    ),
    disabledBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: StudioPalette.border),
    ),
  );
}

class ScoreGaugePainter extends CustomPainter {
  final double score;
  final bool active;

  ScoreGaugePainter({required this.score, required this.active});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = size.width / 2 - 7;

    final trackPaint = Paint()
      ..color = StudioPalette.bgMuted
      ..strokeWidth = 7
      ..style = PaintingStyle.stroke;
    canvas.drawCircle(center, radius, trackPaint);

    if (!active || score <= 0) return;

    final sweep = (score.clamp(0.0, 100.0) / 100.0) * 2 * math.pi;
    final arcPaint = Paint()
      ..shader = const LinearGradient(
        colors: [StudioPalette.voltLime, StudioPalette.indigo],
      ).createShader(Rect.fromCircle(center: center, radius: radius))
      ..strokeWidth = 7
      ..strokeCap = StrokeCap.round
      ..style = PaintingStyle.stroke;

    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      -math.pi / 2,
      sweep,
      false,
      arcPaint,
    );
  }

  @override
  bool shouldRepaint(covariant ScoreGaugePainter oldDelegate) {
    return oldDelegate.score != score || oldDelegate.active != active;
  }
}
