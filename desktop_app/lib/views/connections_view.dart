import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../state/studio_controller.dart';
import '../theme/studio_theme.dart';

class ConnectionsView extends StatefulWidget {
  final StudioController controller;

  const ConnectionsView({super.key, required this.controller});

  @override
  State<ConnectionsView> createState() => _ConnectionsViewState();
}

class _ConnectionsViewState extends State<ConnectionsView> {
  final TextEditingController _igUserIdCtrl = TextEditingController();
  final TextEditingController _igTokenCtrl = TextEditingController();
  final TextEditingController _igUsernameCtrl = TextEditingController();
  final TextEditingController _igNameCtrl = TextEditingController();
  final TextEditingController _igPageIdCtrl = TextEditingController();

  final TextEditingController _brandHandleCtrl = TextEditingController();
  final TextEditingController _defaultTopicCtrl = TextEditingController();
  final TextEditingController _defaultHashtagsCtrl = TextEditingController();

  bool _obscureIgToken = true;
  bool _userEditedForm = false;

  @override
  void initState() {
    super.initState();
    _syncFromSnapshot();
    widget.controller.addListener(_onControllerUpdated);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerUpdated);
    _igUserIdCtrl.dispose();
    _igTokenCtrl.dispose();
    _igUsernameCtrl.dispose();
    _igNameCtrl.dispose();
    _igPageIdCtrl.dispose();
    _brandHandleCtrl.dispose();
    _defaultTopicCtrl.dispose();
    _defaultHashtagsCtrl.dispose();
    super.dispose();
  }

  void _onControllerUpdated() {
    if (!_userEditedForm && mounted) {
      _syncFromSnapshot();
    }
  }

  void _syncFromSnapshot({bool force = false}) {
    final s = widget.controller.localCreds;
    if ((force || _igUserIdCtrl.text.isEmpty) && s.igUserId.isNotEmpty) {
      _igUserIdCtrl.text = s.igUserId;
    }
    if ((force || _igTokenCtrl.text.isEmpty) && s.igAccessToken.isNotEmpty) {
      _igTokenCtrl.text = s.igAccessToken;
    }
    if ((force || _igUsernameCtrl.text.isEmpty) && s.igUsername.isNotEmpty) {
      _igUsernameCtrl.text = s.igUsername;
    }
    if ((force || _igNameCtrl.text.isEmpty) && s.igName.isNotEmpty) {
      _igNameCtrl.text = s.igName;
    }
    if ((force || _igPageIdCtrl.text.isEmpty) && s.igPageId.isNotEmpty) {
      _igPageIdCtrl.text = s.igPageId;
    }
    if (_brandHandleCtrl.text.isEmpty && s.brandHandle.isNotEmpty) {
      _brandHandleCtrl.text = s.brandHandle;
    }
    if (_defaultTopicCtrl.text.isEmpty && s.defaultTopic.isNotEmpty) {
      _defaultTopicCtrl.text = s.defaultTopic;
    }
    if (_defaultHashtagsCtrl.text.isEmpty && s.defaultHashtags.isNotEmpty) {
      _defaultHashtagsCtrl.text = s.defaultHashtags;
    }
  }

  void _markEdited() {
    _userEditedForm = true;
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 980;
        if (isWide) {
          return SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    children: [
                      _buildYouTubeCard(),
                      const SizedBox(height: 16),
                      _buildCookiesAndBrandingCard(),
                    ],
                  ),
                ),
                const SizedBox(width: 20),
                Expanded(child: _buildInstagramCard()),
              ],
            ),
          );
        }

        return ListView(
          padding: const EdgeInsets.all(20),
          children: [
            _buildYouTubeCard(),
            const SizedBox(height: 16),
            _buildInstagramCard(),
            const SizedBox(height: 16),
            _buildCookiesAndBrandingCard(),
          ],
        );
      },
    );
  }

  Widget _buildYouTubeCard() {
    final c = widget.controller;
    final creds = c.localCreds;
    final ch = c.channelInfo;

    final statusPill = c.ytChecking
        ? const StatusPill(
            label: 'Verifying...',
            foreground: StudioPalette.indigo,
            background: StudioPalette.indigoSoft,
            dot: true,
          )
        : (c.ytVerified
            ? const StatusPill(
                label: 'Verified Live',
                foreground: StudioPalette.emerald,
                background: StudioPalette.emeraldSoft,
                dot: true,
              )
            : const StatusPill(
                label: 'Not Connected',
                foreground: StudioPalette.amber,
                background: StudioPalette.amberSoft,
                dot: true,
              ));

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'YouTube Data API v3 (OAuth 2.0)',
            subtitle: 'Import Google OAuth secrets and authorize your channel',
            trailing: statusPill,
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: StudioPalette.bgSubtle,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: StudioPalette.border),
            ),
            child: Column(
              children: [
                _FileStatusRow(
                  label: 'client_secrets.json',
                  present: creds.hasClientSecrets,
                  detail: creds.hasClientSecrets ? 'Imported' : 'Missing',
                ),
                const Divider(height: 16, color: StudioPalette.border),
                _FileStatusRow(
                  label: 'token.json',
                  present: creds.hasTokenJson,
                  detail: creds.hasTokenJson ? 'Present' : 'Not Authorized',
                ),
                if (c.ytVerified && ch != null) ...[
                  const Divider(height: 16, color: StudioPalette.border),
                  _InfoKeyValRow(
                    label: 'Channel',
                    value: (ch['title'] ?? 'Verified Channel').toString(),
                  ),
                  const SizedBox(height: 4),
                  _InfoKeyValRow(
                    label: 'Handle',
                    value: (ch['custom_url'] ?? '-').toString(),
                  ),
                  const SizedBox(height: 4),
                  _InfoKeyValRow(
                    label: 'Channel ID',
                    value: (ch['channel_id'] ?? '-').toString(),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              OutlinedButton.icon(
                onPressed: c.importClientSecrets,
                icon: const Icon(Icons.file_upload_outlined, size: 17),
                label: const Text('Import client_secrets.json'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.ink,
                  side: const BorderSide(color: StudioPalette.borderStrong),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              FilledButton.icon(
                onPressed: c.isConnectingYouTube ? null : c.connectYouTubeOAuth,
                icon: c.isConnectingYouTube
                    ? const SizedBox(
                        width: 15,
                        height: 15,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.open_in_browser_rounded, size: 17),
                label: Text(
                  c.isConnectingYouTube
                      ? 'Waiting for Browser...'
                      : 'Connect YouTube (Browser OAuth)',
                ),
                style: FilledButton.styleFrom(
                  backgroundColor: StudioPalette.indigo,
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              OutlinedButton.icon(
                onPressed: c.ytChecking
                    ? null
                    : () => c.verifyYouTubeLive(quiet: false),
                icon: const Icon(Icons.verified_outlined, size: 16),
                label: const Text('Verify Live'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.emerald,
                  side: const BorderSide(color: StudioPalette.emerald),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              if (creds.hasTokenJson || c.ytVerified)
                TextButton.icon(
                  onPressed: c.disconnectYouTube,
                  icon: const Icon(
                    Icons.logout_rounded,
                    size: 16,
                    color: StudioPalette.crimson,
                  ),
                  label: const Text(
                    'Clear Token',
                    style: TextStyle(color: StudioPalette.crimson),
                  ),
                ),
            ],
          ),
          if (c.isConnectingYouTube && c.pendingOAuthUrl != null) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: StudioPalette.bgMuted,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: StudioPalette.borderStrong),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'If your browser did not open automatically, launch or copy the consent link below:',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: StudioPalette.ink,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      OutlinedButton.icon(
                        onPressed: () =>
                            c.openUrlInBrowser(c.pendingOAuthUrl!),
                        icon: const Icon(Icons.launch_rounded, size: 15),
                        label: const Text('Open Browser'),
                      ),
                      OutlinedButton.icon(
                        onPressed: () async {
                          final navigator = ScaffoldMessenger.of(context);
                          await Clipboard.setData(
                            ClipboardData(text: c.pendingOAuthUrl!),
                          );
                          if (!mounted) return;
                          navigator.showSnackBar(
                            const SnackBar(
                              content: Text('Copied Google OAuth URL to clipboard.'),
                              duration: Duration(seconds: 2),
                            ),
                          );
                        },
                        icon: const Icon(Icons.copy_rounded, size: 15),
                        label: const Text('Copy OAuth Link'),
                      ),
                      TextButton.icon(
                        onPressed: c.cancelYouTubeOAuth,
                        icon: const Icon(
                          Icons.close_rounded,
                          size: 16,
                          color: StudioPalette.crimson,
                        ),
                        label: const Text(
                          'Cancel',
                          style: TextStyle(color: StudioPalette.crimson),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
          if (c.ytLastError != null &&
              c.ytLastError!.isNotEmpty &&
              !c.ytVerified &&
              !c.isConnectingYouTube) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: StudioPalette.crimsonSoft,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: StudioPalette.crimson.withValues(alpha: 0.35),
                ),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(
                    Icons.error_outline_rounded,
                    size: 16,
                    color: StudioPalette.crimson,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      c.ytLastError!,
                      style: const TextStyle(
                        fontSize: 12,
                        color: StudioPalette.crimson,
                        fontWeight: FontWeight.w500,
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

  Widget _buildInstagramCard() {
    final c = widget.controller;
    final ig = c.instaInfo;

    final statusPill = c.igChecking
        ? const StatusPill(
            label: 'Verifying...',
            foreground: StudioPalette.indigo,
            background: StudioPalette.indigoSoft,
            dot: true,
          )
        : (c.igVerified
            ? StatusPill(
                label: 'Verified (@${ig?['username'] ?? 'connected'})',
                foreground: StudioPalette.emerald,
                background: StudioPalette.emeraldSoft,
                dot: true,
              )
            : const StatusPill(
                label: 'Not Connected',
                foreground: StudioPalette.textSecondary,
                background: StudioPalette.bgMuted,
                dot: true,
              ));

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Instagram Reels Graph API (Optional)',
            subtitle: 'Configure Meta Business Graph credentials for Reels auto-posting',
            trailing: statusPill,
          ),
          const SizedBox(height: 14),
          _LabeledTextField(
            label: 'Instagram Business User ID',
            controller: _igUserIdCtrl,
            hint: 'e.g. 1784xxxxxxxxxxxxx',
            onChanged: (_) => _markEdited(),
          ),
          const SizedBox(height: 12),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Meta Graph Access Token',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                  color: StudioPalette.textSecondary,
                ),
              ),
              const SizedBox(height: 6),
              TextField(
                controller: _igTokenCtrl,
                obscureText: _obscureIgToken,
                onChanged: (_) => _markEdited(),
                style: const TextStyle(
                  fontFamily: 'Consolas',
                  fontSize: 12.5,
                  color: StudioPalette.ink,
                ),
                decoration: studioInputDecoration(
                  hintText: 'EAA...',
                  dense: true,
                  suffixIcon: IconButton(
                    icon: Icon(
                      _obscureIgToken
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                      size: 18,
                      color: StudioPalette.textSecondary,
                    ),
                    onPressed: () =>
                        setState(() => _obscureIgToken = !_obscureIgToken),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: _LabeledTextField(
                  label: 'Instagram Username',
                  controller: _igUsernameCtrl,
                  hint: 'your_handle',
                  onChanged: (_) => _markEdited(),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _LabeledTextField(
                  label: 'Display Name (Optional)',
                  controller: _igNameCtrl,
                  hint: 'Creator Studio',
                  onChanged: (_) => _markEdited(),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _LabeledTextField(
            label: 'Facebook Page ID (Optional)',
            controller: _igPageIdCtrl,
            hint: 'Linked Facebook Page numeric ID',
            onChanged: (_) => _markEdited(),
          ),
          if (c.igVerified && ig != null) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: StudioPalette.emeraldSoft,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: StudioPalette.emerald.withValues(alpha: 0.25),
                ),
              ),
              child: Row(
                children: [
                  const Icon(
                    Icons.verified_rounded,
                    size: 16,
                    color: StudioPalette.emerald,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Verified: ${ig['name'] ?? ''} (@${ig['username'] ?? ''}) • ${ig['followers_count'] ?? 0} followers',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: StudioPalette.emerald,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
          if (c.igLastError != null &&
              c.igLastError!.isNotEmpty &&
              !c.igVerified) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: StudioPalette.crimsonSoft,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: StudioPalette.crimson.withValues(alpha: 0.35),
                ),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(
                    Icons.error_outline_rounded,
                    size: 16,
                    color: StudioPalette.crimson,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      c.igLastError!,
                      style: const TextStyle(
                        fontSize: 12,
                        color: StudioPalette.crimson,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 16),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              OutlinedButton.icon(
                onPressed: () async {
                  _userEditedForm = false;
                  await c.importInstagramCredentials();
                  if (mounted) {
                    setState(() {
                      _syncFromSnapshot(force: true);
                    });
                  }
                },
                icon: const Icon(Icons.upload_file_outlined, size: 16),
                label: const Text('Import instagram_credentials.json'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.ink,
                  side: const BorderSide(color: StudioPalette.borderStrong),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              FilledButton.icon(
                onPressed: () async {
                  _userEditedForm = false;
                  await c.saveInstagramCredentials(
                    igUserId: _igUserIdCtrl.text,
                    accessToken: _igTokenCtrl.text,
                    username: _igUsernameCtrl.text,
                    name: _igNameCtrl.text,
                    pageId: _igPageIdCtrl.text,
                  );
                },
                icon: const Icon(Icons.save_outlined, size: 17),
                label: const Text('Save Instagram Credentials'),
                style: FilledButton.styleFrom(
                  backgroundColor: StudioPalette.coral,
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
              OutlinedButton.icon(
                onPressed: c.igChecking
                    ? null
                    : () async {
                        final uid = _igUserIdCtrl.text.trim();
                        final tok = _igTokenCtrl.text.trim();
                        final needsSave = uid.isNotEmpty &&
                            tok.isNotEmpty &&
                            (!c.localCreds.hasInstagramJson ||
                                uid != c.localCreds.igUserId ||
                                tok != c.localCreds.igAccessToken);
                        if (needsSave) {
                          _userEditedForm = false;
                          await c.saveInstagramCredentials(
                            igUserId: _igUserIdCtrl.text,
                            accessToken: _igTokenCtrl.text,
                            username: _igUsernameCtrl.text,
                            name: _igNameCtrl.text,
                            pageId: _igPageIdCtrl.text,
                          );
                        } else {
                          await c.verifyInstagramLive(quiet: false);
                        }
                      },
                icon: const Icon(Icons.verified_outlined, size: 16),
                label: Text(
                  c.igChecking ? 'Verifying...' : 'Verify Instagram',
                ),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.ink,
                  side: const BorderSide(color: StudioPalette.borderStrong),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildCookiesAndBrandingCard() {
    final c = widget.controller;
    final creds = c.localCreds;

    return StudioCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          StudioCardHeader(
            title: 'Cookies & Channel Branding',
            subtitle: 'Optional yt-dlp cookies and default config.json metadata',
            trailing: StatusPill(
              label: creds.hasCookies
                  ? '${creds.cookieEntries} Cookies'
                  : 'No Cookies',
              foreground: creds.hasCookies
                  ? StudioPalette.emerald
                  : StudioPalette.textSecondary,
              background: creds.hasCookies
                  ? StudioPalette.emeraldSoft
                  : StudioPalette.bgMuted,
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: Text(
                  creds.hasCookies
                      ? 'cookies.txt active (${creds.cookieEntries} entries loaded)'
                      : 'Optional: import Netscape cookies.txt if YouTube throttles downloads.',
                  style: const TextStyle(
                    fontSize: 12,
                    color: StudioPalette.textSecondary,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              OutlinedButton.icon(
                onPressed: c.importCookiesTxt,
                icon: const Icon(Icons.cookie_outlined, size: 16),
                label: const Text('Import YT cookies.txt (Optional)'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: StudioPalette.ink,
                  side: const BorderSide(color: StudioPalette.borderStrong),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 10,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
            ],
          ),
          const Divider(height: 24, color: StudioPalette.border),
          Row(
            children: [
              Expanded(
                child: _LabeledTextField(
                  label: 'Brand @Handle',
                  controller: _brandHandleCtrl,
                  hint: '@yourchannel',
                  onChanged: (_) => _markEdited(),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _LabeledTextField(
                  label: 'Default Topic',
                  controller: _defaultTopicCtrl,
                  hint: 'Gaming Highlights',
                  onChanged: (_) => _markEdited(),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _LabeledTextField(
            label: 'Default Hashtags',
            controller: _defaultHashtagsCtrl,
            hint: '#Shorts #Highlights #Gaming',
            onChanged: (_) => _markEdited(),
          ),
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: () => c.saveBrandingConfig(
              brandHandle: _brandHandleCtrl.text,
              defaultTopic: _defaultTopicCtrl.text,
              defaultHashtags: _defaultHashtagsCtrl.text,
            ),
            icon: const Icon(Icons.check_rounded, size: 17),
            label: const Text('Save Branding Config'),
            style: FilledButton.styleFrom(
              backgroundColor: StudioPalette.indigo,
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(8),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _FileStatusRow extends StatelessWidget {
  final String label;
  final bool present;
  final String detail;

  const _FileStatusRow({
    required this.label,
    required this.present,
    required this.detail,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(
          present ? Icons.check_circle_rounded : Icons.radio_button_unchecked,
          size: 16,
          color: present ? StudioPalette.emerald : StudioPalette.textMuted,
        ),
        const SizedBox(width: 8),
        Text(
          label,
          style: const TextStyle(
            fontFamily: 'Consolas',
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: StudioPalette.ink,
          ),
        ),
        const Spacer(),
        Text(
          detail,
          style: TextStyle(
            fontSize: 11.5,
            fontWeight: FontWeight.w700,
            color: present ? StudioPalette.emerald : StudioPalette.textSecondary,
          ),
        ),
      ],
    );
  }
}

class _InfoKeyValRow extends StatelessWidget {
  final String label;
  final String value;

  const _InfoKeyValRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 11.5,
            color: StudioPalette.textSecondary,
          ),
        ),
        Flexible(
          child: Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: StudioPalette.ink,
            ),
          ),
        ),
      ],
    );
  }
}

class _LabeledTextField extends StatelessWidget {
  final String label;
  final TextEditingController controller;
  final String hint;
  final ValueChanged<String>? onChanged;

  const _LabeledTextField({
    required this.label,
    required this.controller,
    required this.hint,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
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
        TextField(
          controller: controller,
          onChanged: onChanged,
          style: const TextStyle(fontSize: 12.5, color: StudioPalette.ink),
          decoration: studioInputDecoration(hintText: hint, dense: true),
        ),
      ],
    );
  }
}
