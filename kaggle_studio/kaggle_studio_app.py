"""
kaggle_studio_app.py - StreamClipBot Studio ("Volt Studio — White, Carbon & Lime/Green")
Built with CustomTkinter.

Top horizontal navigation header + asymmetric two-column split workspace:
  - Left Column : Interactive Setup, Launch Builder, and Verification/Cloud Package cards
  - Right Column: Sticky Workspace Readiness inspector + Carbon Code Terminal
"""

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog
from typing import Any, Dict, Optional

import customtkinter as ctk
try:
    from PIL import Image
except ImportError:
    Image = None

STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

import code_templates
import token_manager

# ==============================================================================
# "VOLT DARK STUDIO" PALETTE (Obsidian Carbon + Emerald & Volt-Lime Icon Accent)
# ==============================================================================
CANVAS_BG = "#0A0E0B"
CARD_BG = "#131B15"
HEADER_BG = "#0F1511"
BORDER_SUBTLE = "#27372B"
INPUT_BG = "#18221B"
SOFT_BG = "#1F2C22"
SOFT_HOVER = "#2A3C2E"
TRAY_BG = "#162019"

INK_PRIMARY = "#F1F6F2"
INK_MUTED = "#A4B5A7"
INK_SUBTLE = "#708274"

INDIGO = "#16A34A"
INDIGO_HOVER = "#15803D"
INDIGO_TINT = "#132B1B"
INDIGO_TINT_HOVER = "#1A3D26"

CORAL = "#0F766E"
CORAL_HOVER = "#115E59"

EMERALD = "#22C55E"
EMERALD_HOVER = "#16A34A"
EMERALD_TINT = "#11291B"

AMBER = "#F59E0B"
AMBER_TINT = "#2B200B"

CRIMSON = "#F87171"
CRIMSON_TINT = "#2B1214"

TERMINAL_BG = "#070B08"
TERMINAL_HEADER = "#121914"
TERMINAL_BORDER = "#223026"
TERMINAL_TEXT = "#F1F6F2"

ENGINE_MAP = {
    "Clips Kitty (Kinetic Captions)": "clips_kitty",
    "Auto Smart Viral AI": "native",
    "Whisper Energy Peak": "whisper_energy",
}

WINDOW_MAP = {
    "5 Minutes (300s)": 300,
    "10 Minutes (600s)": 600,
    "15 Minutes (900s)": 900,
    "20 Minutes (1200s)": 1200,
}

COOLDOWN_MAP = {
    "No Delay (0s)": 0,
    "5 Minutes (300s)": 300,
    "10 Minutes (600s)": 600,
    "15 Minutes (900s)": 900,
}

TEMPLATE_OPTIONS = [
    "Auto Smart (Facecam Split or Blur)",
    "Cinematic Blur Canvas (100% Unstretched)",
    "Pro Fullscreen 9:16 (Centered Fill)",
    "Split Stack (Streamer Top + Game Bottom)",
]

QUICK_TOPICS = (
    "Gaming Highlights",
    "Valorant",
    "Minecraft",
    "Podcast Clips",
    "Esports",
)

NICHE_PRESETS = [
    "Gaming Highlights",
    "Valorant",
    "Minecraft",
    "Podcast Clips",
    "Esports",
    "IRL Streams",
]


def _font(size: int, weight: str = "normal", family: str = "Segoe UI") -> ctk.CTkFont:
    """Returns a CTkFont strictly enforcing integer font size for Windows stability."""
    return ctk.CTkFont(family=family, size=int(size), weight=weight)


class KaggleStudioApp(ctk.CTk):
    """StreamClipBot Volt Dark Studio for OAuth setup, Kaggle cells, and Cloud ZIP builds."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        self.title("StreamClipBot Studio — Cloud Setup & Launch Builder")
        self.geometry("1220x770")
        self.minsize(1020, 640)
        self.configure(fg_color=CANVAS_BG)

        ico_path = os.path.join(STUDIO_DIR, "assets", "app_icon.ico")
        if os.path.isfile(ico_path):
            try:
                self.iconbitmap(ico_path)
            except Exception:
                pass
        self._logo_ctk_image = None

        self._active_tab = "setup"
        self._is_busy = False
        self._last_oauth_url = ""
        self._summary: Dict[str, Any] = {}
        self._last_zip_report: Optional[Dict[str, Any]] = None
        self._pages: Dict[str, ctk.CTkFrame] = {}
        self._header_tab_btns: Dict[str, ctk.CTkButton] = {}
        self._setup_cell_mode = "Step 2: Token & Config"
        self._verify_inspector_mode = "Step 3: Verify Cell"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)  # Top Header
        self.grid_rowconfigure(1, weight=1)  # Split Workspace
        self.grid_rowconfigure(2, weight=0)  # Status Strip

        self._build_top_header()
        self._build_split_workspace()
        self._build_status_strip()

        self._build_setup_page()
        self._build_launch_page()
        self._build_verify_page()

        self._refresh_all_state()
        self._switch_tab("setup")

    # ==========================================================================
    # TOP HORIZONTAL HEADER CHROME
    # ==========================================================================
    def _build_top_header(self) -> None:
        header_wrap = ctk.CTkFrame(self, fg_color=HEADER_BG, corner_radius=0)
        header_wrap.grid(row=0, column=0, sticky="ew")
        header_wrap.grid_columnconfigure(0, weight=0)
        header_wrap.grid_columnconfigure(1, weight=1)
        header_wrap.grid_columnconfigure(2, weight=0)

        # Left Brand Lockup
        brand = ctk.CTkFrame(header_wrap, fg_color="transparent")
        brand.grid(row=0, column=0, padx=(18, 12), pady=12, sticky="w")

        logo_png = os.path.join(STUDIO_DIR, "assets", "app_logo.png")
        if Image is not None and os.path.isfile(logo_png):
            try:
                pil_logo = Image.open(logo_png).convert("RGBA")
                self._logo_ctk_image = ctk.CTkImage(
                    light_image=pil_logo, dark_image=pil_logo, size=(38, 38)
                )
            except Exception:
                self._logo_ctk_image = None

        if self._logo_ctk_image is not None:
            logo_badge = ctk.CTkLabel(
                brand,
                text="",
                image=self._logo_ctk_image,
                width=40,
                height=40,
                fg_color="transparent",
            )
        else:
            logo_badge = ctk.CTkLabel(
                brand,
                text="SC",
                width=36,
                height=36,
                corner_radius=10,
                fg_color=INDIGO,
                text_color="#FFFFFF",
                font=_font(14, "bold"),
            )
        logo_badge.pack(side="left", padx=(0, 10))

        title_col = ctk.CTkFrame(brand, fg_color="transparent")
        title_col.pack(side="left")
        ctk.CTkLabel(
            title_col,
            text="StreamClipBot Studio",
            font=_font(16, "bold"),
            text_color=INK_PRIMARY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Kaggle 0-Home-Data & OAuth Workspace",
            font=_font(11),
            text_color=INK_MUTED,
            anchor="w",
        ).pack(anchor="w")

        # Center Segmented Pill Workspace Tabs
        tray = ctk.CTkFrame(
            header_wrap,
            fg_color=TRAY_BG,
            corner_radius=10,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        tray.grid(row=0, column=1, pady=12)

        tabs = [
            ("setup", "1. Setup & Accounts"),
            ("launch", "2. Launch Code Builder"),
            ("verify", "3. Verify & Cloud Package"),
        ]
        for idx, (key, label) in enumerate(tabs):
            btn = ctk.CTkButton(
                tray,
                text=label,
                height=34,
                corner_radius=8,
                font=_font(12, "bold"),
                fg_color="transparent",
                hover_color=SOFT_HOVER,
                text_color=INK_MUTED,
                command=lambda k=key: self._switch_tab(k),
            )
            pad_l = 4 if idx == 0 else 2
            pad_r = 4 if idx == len(tabs) - 1 else 2
            btn.pack(side="left", padx=(pad_l, pad_r), pady=4)
            self._header_tab_btns[key] = btn

        # Right Quick-Action Buttons
        actions = ctk.CTkFrame(header_wrap, fg_color="transparent")
        actions.grid(row=0, column=2, padx=(12, 18), pady=12, sticky="e")

        self.header_build_zip_btn = ctk.CTkButton(
            actions,
            text="Build Cloud ZIP",
            height=36,
            width=138,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color="#122117",
            hover_color="#182C1E",
            text_color="#A3E635",
            border_width=1,
            border_color="#84CC16",
            command=self._on_build_cloud_zip,
        )
        self.header_build_zip_btn.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Open Repo",
            height=36,
            width=102,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._open_repo_folder,
        ).pack(side="left")

        # 1px Hairline bottom divider
        ctk.CTkFrame(header_wrap, height=1, fg_color=BORDER_SUBTLE).grid(
            row=1, column=0, columnspan=3, sticky="ew"
        )

    # ==========================================================================
    # ASYMMETRIC TWO-COLUMN SPLIT WORKSPACE
    # ==========================================================================
    def _build_split_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color=CANVAS_BG, corner_radius=0)
        workspace.grid(row=1, column=0, sticky="nsew", padx=18, pady=14)
        workspace.grid_columnconfigure(0, weight=11, minsize=500)
        workspace.grid_columnconfigure(1, weight=9, minsize=440)
        workspace.grid_rowconfigure(0, weight=1)

        # Left Column: Scrollable Configuration Canvas
        self.left_scroll = ctk.CTkScrollableFrame(
            workspace,
            fg_color=CANVAS_BG,
            corner_radius=0,
            scrollbar_button_color="#2D3D31",
            scrollbar_button_hover_color="#3E5544",
        )
        self.left_scroll.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.left_scroll.grid_columnconfigure(0, weight=1)

        # Right Column: Sticky Readiness + Dark Code Terminal Inspector
        self.right_panel = ctk.CTkFrame(workspace, fg_color="transparent")
        self.right_panel.grid(row=0, column=1, sticky="nsew")
        self.right_panel.grid_columnconfigure(0, weight=1)
        self.right_panel.grid_rowconfigure(0, weight=0)
        self.right_panel.grid_rowconfigure(1, weight=1)

        self._build_readiness_card()
        self._build_terminal_inspector_card()

    def _build_readiness_card(self) -> None:
        card = ctk.CTkFrame(
            self.right_panel,
            fg_color=CARD_BG,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, padx=14, pady=(12, 8), sticky="ew")

        ctk.CTkLabel(
            top,
            text="WORKSPACE READINESS",
            font=_font(11, "bold"),
            text_color=INK_MUTED,
        ).pack(side="left")

        self.readiness_pill = ctk.CTkLabel(
            top,
            text="Checking...",
            corner_radius=8,
            padx=10,
            pady=3,
            fg_color=SOFT_BG,
            text_color=INK_MUTED,
            font=_font(11, "bold"),
        )
        self.readiness_pill.pack(side="right")

        self._badge_labels: Dict[str, ctk.CTkLabel] = {}
        badge_specs = [
            ("secrets", "Client Secrets", 1, 0),
            ("youtube", "YouTube OAuth", 1, 1),
            ("instagram", "Instagram Reels", 2, 0),
            ("cookies", "YT Cookies", 2, 1),
            ("branding", "Branding Config", 3, 0),
            ("cloud_zip", "Cloud ZIP", 3, 1),
        ]
        for key, title, r, c in badge_specs:
            cell = ctk.CTkFrame(
                card,
                fg_color=INPUT_BG,
                corner_radius=8,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            pad_l = 14 if c == 0 else 5
            pad_r = 5 if c == 0 else 14
            pad_b = 12 if r == 3 else 6
            cell.grid(row=r, column=c, padx=(pad_l, pad_r), pady=(0, pad_b), sticky="ew")

            ctk.CTkLabel(
                cell,
                text=title,
                font=_font(10, "bold"),
                text_color=INK_MUTED,
                anchor="w",
            ).pack(fill="x", padx=10, pady=(6, 1))

            val_lbl = ctk.CTkLabel(
                cell,
                text="...",
                font=_font(11, "bold"),
                text_color=INK_PRIMARY,
                anchor="w",
            )
            val_lbl.pack(fill="x", padx=10, pady=(0, 6))
            self._badge_labels[key] = val_lbl

    def _build_terminal_inspector_card(self) -> None:
        card = ctk.CTkFrame(
            self.right_panel,
            fg_color=CARD_BG,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.grid(row=1, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        # White Card Header Bar
        hdr = ctk.CTkFrame(card, fg_color="transparent")
        hdr.grid(row=0, column=0, padx=14, pady=(12, 8), sticky="ew")

        title_wrap = ctk.CTkFrame(hdr, fg_color="transparent")
        title_wrap.pack(side="left", fill="x", expand=True)

        self.inspector_title_lbl = ctk.CTkLabel(
            title_wrap,
            text="Kaggle Setup Output",
            font=_font(14, "bold"),
            text_color=INK_PRIMARY,
            anchor="w",
        )
        self.inspector_title_lbl.pack(anchor="w")

        self.inspector_sub_lbl = ctk.CTkLabel(
            title_wrap,
            text="Copy-paste ready Python cell for Kaggle Notebook",
            font=_font(11),
            text_color=INK_MUTED,
            anchor="w",
        )
        self.inspector_sub_lbl.pack(anchor="w")

        self.copy_inspector_btn = ctk.CTkButton(
            hdr,
            text="Copy Code",
            width=118,
            height=34,
            corner_radius=8,
            font=_font(12, "bold"),
            fg_color=EMERALD,
            hover_color=EMERALD_HOVER,
            text_color="#FFFFFF",
            command=self._copy_inspector_code,
        )
        self.copy_inspector_btn.pack(side="right")

        # Dark Obsidian Code Terminal Container (#1C1917)
        term_wrap = ctk.CTkFrame(
            card,
            fg_color=TERMINAL_BG,
            corner_radius=10,
            border_width=1,
            border_color=TERMINAL_BORDER,
        )
        term_wrap.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="nsew")
        term_wrap.grid_columnconfigure(0, weight=1)
        term_wrap.grid_rowconfigure(1, weight=1)

        self.term_toolbar = ctk.CTkFrame(term_wrap, fg_color=TERMINAL_HEADER, corner_radius=8)
        self.term_toolbar.grid(row=0, column=0, padx=8, pady=(8, 4), sticky="ew")

        self.inspector_switcher = ctk.CTkSegmentedButton(
            self.term_toolbar,
            values=["Step 1: Bootstrap", "Step 2: Token & Config", "Optional: YT Cookies"],
            font=_font(11, "bold"),
            fg_color=TERMINAL_HEADER,
            selected_color=INDIGO,
            selected_hover_color=INDIGO_HOVER,
            unselected_color=TERMINAL_HEADER,
            unselected_hover_color=SOFT_HOVER,
            text_color=TERMINAL_TEXT,
            command=self._on_inspector_switch,
        )
        self.inspector_switcher.set(self._setup_cell_mode)
        self.inspector_switcher.pack(side="left", padx=4, pady=4)

        self.terminal_mode_pill = ctk.CTkLabel(
            self.term_toolbar,
            text="PYTHON CELL",
            corner_radius=6,
            padx=8,
            pady=2,
            fg_color=SOFT_BG,
            text_color=INK_MUTED,
            font=_font(10, "bold"),
        )
        self.terminal_mode_pill.pack(side="right", padx=8, pady=4)

        self.code_textbox = ctk.CTkTextbox(
            term_wrap,
            font=_font(12, family="Consolas"),
            fg_color=TERMINAL_BG,
            text_color=TERMINAL_TEXT,
            border_width=0,
            corner_radius=8,
            wrap="none",
        )
        self.code_textbox.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="nsew")

    def _build_status_strip(self) -> None:
        strip = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=36)
        strip.grid(row=2, column=0, sticky="ew")
        strip.grid_columnconfigure(0, weight=1)

        ctk.CTkFrame(strip, height=1, fg_color=BORDER_SUBTLE).grid(
            row=0, column=0, columnspan=2, sticky="ew"
        )

        self.status_label = ctk.CTkLabel(
            strip,
            text="Ready. Configure accounts or build a clean StreamClipBot_Cloud.zip package.",
            font=_font(11),
            text_color=INK_MUTED,
            anchor="w",
        )
        self.status_label.grid(row=1, column=0, padx=18, pady=6, sticky="ew")

        self.progress_bar = ctk.CTkProgressBar(
            strip, width=160, height=8, mode="indeterminate", progress_color=INDIGO
        )
        self.progress_bar.grid(row=1, column=1, padx=18, pady=6)
        self.progress_bar.set(0)
        self.progress_bar.grid_remove()

    # ==========================================================================
    # TAB SWITCHING & CARD BUILDERS
    # ==========================================================================
    def _create_card(self, parent: ctk.CTkFrame, row: int, title: str, subtitle: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=CARD_BG,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)

        hdr = ctk.CTkFrame(card, fg_color="transparent")
        hdr.grid(row=0, column=0, padx=16, pady=(14, 6), sticky="ew")
        ctk.CTkLabel(
            hdr,
            text=title,
            font=_font(15, "bold"),
            text_color=INK_PRIMARY,
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            hdr,
            text=subtitle,
            font=_font(12),
            text_color=INK_MUTED,
            anchor="w",
            wraplength=540,
            justify="left",
        ).pack(fill="x", pady=(2, 0))

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=1, column=0, padx=16, pady=(4, 14), sticky="ew")
        body.grid_columnconfigure(0, weight=1)
        return body

    def _switch_tab(self, key: str) -> None:
        self._active_tab = key
        for k, page in self._pages.items():
            if k == key:
                page.grid(row=0, column=0, sticky="ew")
            else:
                page.grid_forget()

        for k, btn in self._header_tab_btns.items():
            if k == key:
                btn.configure(fg_color=INDIGO, hover_color=INDIGO_HOVER, text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", hover_color=SOFT_HOVER, text_color=INK_MUTED)

        try:
            self.left_scroll._parent_canvas.yview_moveto(0)
        except Exception:
            pass

        self._sync_inspector_for_tab()

    # ==========================================================================
    # TAB 1: SETUP & ACCOUNTS
    # ==========================================================================
    def _build_setup_page(self) -> None:
        page = ctk.CTkFrame(self.left_scroll, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self._pages["setup"] = page

        # Card 1: YouTube OAuth & client_secrets.json
        yt_body = self._create_card(
            page,
            row=0,
            title="YouTube Channel & OAuth 2.0",
            subtitle="Import your Google Cloud Desktop client_secrets.json, then authorize your channel via browser OAuth.",
        )

        self.yt_detail_banner = ctk.CTkLabel(
            yt_body,
            text="Status: Checking...",
            font=_font(12, "bold"),
            text_color=INK_PRIMARY,
            fg_color=INPUT_BG,
            corner_radius=8,
            anchor="w",
            padx=12,
            pady=8,
        )
        self.yt_detail_banner.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        yt_btns = ctk.CTkFrame(yt_body, fg_color="transparent")
        yt_btns.grid(row=1, column=0, sticky="ew")

        self.import_secrets_btn = ctk.CTkButton(
            yt_btns,
            text="Import client_secrets.json",
            height=36,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_import_client_secrets,
        )
        self.import_secrets_btn.pack(side="left", padx=(0, 10))

        self.gen_token_btn = ctk.CTkButton(
            yt_btns,
            text="Generate Fresh YouTube Token",
            height=36,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            text_color="#FFFFFF",
            command=self._on_generate_fresh_token,
        )
        self.gen_token_btn.pack(side="left", padx=(0, 10))

        self.verify_yt_btn = ctk.CTkButton(
            yt_btns,
            text="Verify Live",
            height=36,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=EMERALD,
            border_width=1,
            border_color=EMERALD,
            command=lambda: self._on_verify_single_account("check_auth"),
        )
        self.verify_yt_btn.pack(side="left")

        self.yt_fallback_row = ctk.CTkFrame(yt_body, fg_color="transparent")
        self.yt_open_url_btn = ctk.CTkButton(
            self.yt_fallback_row,
            text="Open Browser Manually",
            height=30,
            corner_radius=8,
            font=_font(11, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_open_oauth_url,
        )
        self.yt_open_url_btn.pack(side="left", padx=(0, 8))

        self.yt_copy_url_btn = ctk.CTkButton(
            self.yt_fallback_row,
            text="Copy OAuth Link",
            height=30,
            corner_radius=8,
            font=_font(11, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_copy_oauth_url,
        )
        self.yt_copy_url_btn.pack(side="left")

        # Card 2: Branding Settings (Optional) -> writes REPO_ROOT/config.json
        brand_body = self._create_card(
            page,
            row=1,
            title="Branding & Default Niche (Optional)",
            subtitle="Configure your channel @handle, caption footer, and default niche. Saved to REPO_ROOT/config.json.",
        )
        brand_body.grid_columnconfigure(0, weight=1)
        brand_body.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            brand_body, text="Creator / Brand @handle", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(
            brand_body, text="Default Niche", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=1, padx=(8, 0), sticky="ew")

        self.brand_handle_entry = ctk.CTkEntry(
            brand_body,
            height=34,
            placeholder_text="e.g. @yourchannel (optional)",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.brand_handle_entry.grid(row=1, column=0, padx=(0, 8), pady=(2, 8), sticky="ew")

        self.brand_niche_combo = ctk.CTkComboBox(
            brand_body,
            height=34,
            values=NICHE_PRESETS,
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            button_color=SOFT_HOVER,
            button_hover_color="#2D3E32",
            text_color=INK_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=INDIGO_TINT,
            dropdown_text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.brand_niche_combo.set(token_manager.DEFAULT_NICHE)
        self.brand_niche_combo.grid(row=1, column=1, padx=(8, 0), pady=(2, 8), sticky="ew")

        ctk.CTkLabel(
            brand_body, text="Caption Footer / CTA (Optional)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=2, column=0, columnspan=2, sticky="ew")

        self.brand_footer_entry = ctk.CTkEntry(
            brand_body,
            height=34,
            placeholder_text="e.g. Subscribe & follow for daily stream highlights!",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.brand_footer_entry.grid(row=3, column=0, columnspan=2, pady=(2, 10), sticky="ew")

        ctk.CTkButton(
            brand_body,
            text="Save Branding Config (config.json)",
            height=34,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            text_color="#FFFFFF",
            command=self._on_save_branding,
        ).grid(row=4, column=0, sticky="w")

        # Card 3: Instagram Reels Credentials (Optional)
        ig_body = self._create_card(
            page,
            row=2,
            title="Instagram Reels Graph API (Optional)",
            subtitle="Optional Meta Graph API setup for dual-posting Reels. Leave blank if using YouTube Shorts only.",
        )
        ig_body.grid_columnconfigure(0, weight=1)
        ig_body.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            ig_body, text="IG User ID", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(
            ig_body, text="Instagram Access Token", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=1, padx=(8, 0), sticky="ew")

        self.ig_uid_entry = ctk.CTkEntry(
            ig_body,
            height=34,
            placeholder_text="178414...",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.ig_uid_entry.grid(row=1, column=0, padx=(0, 8), pady=(2, 8), sticky="ew")

        self.ig_token_entry = ctk.CTkEntry(
            ig_body,
            height=34,
            show="*",
            placeholder_text="EAA...",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.ig_token_entry.grid(row=1, column=1, padx=(8, 0), pady=(2, 8), sticky="ew")

        ctk.CTkLabel(
            ig_body, text="Instagram Username (Optional)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=2, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(
            ig_body, text="Display Name (Optional)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=2, column=1, padx=(8, 0), sticky="ew")

        self.ig_username_entry = ctk.CTkEntry(
            ig_body,
            height=34,
            placeholder_text="yourhandle (without @)",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.ig_username_entry.grid(row=3, column=0, padx=(0, 8), pady=(2, 10), sticky="ew")

        self.ig_name_entry = ctk.CTkEntry(
            ig_body,
            height=34,
            placeholder_text="Your Channel Name",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.ig_name_entry.grid(row=3, column=1, padx=(8, 0), pady=(2, 8), sticky="ew")

        ctk.CTkLabel(
            ig_body, text="Facebook Page ID (Optional)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=4, column=0, padx=(0, 8), sticky="ew")

        self.ig_page_entry = ctk.CTkEntry(
            ig_body,
            height=34,
            placeholder_text="Linked Facebook Page ID (if needed)",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.ig_page_entry.grid(row=5, column=0, padx=(0, 8), pady=(2, 8), sticky="ew")

        self.ig_detail_banner = ctk.CTkLabel(
            ig_body,
            text="Not configured yet — import instagram_credentials.json or fill fields below.",
            font=_font(11),
            text_color=INK_MUTED,
            fg_color=INPUT_BG,
            corner_radius=8,
            anchor="w",
            padx=10,
            pady=6,
        )
        self.ig_detail_banner.grid(row=5, column=1, padx=(8, 0), pady=(2, 8), sticky="ew")

        ig_actions = ctk.CTkFrame(ig_body, fg_color="transparent")
        ig_actions.grid(row=6, column=0, columnspan=2, sticky="ew")

        self.ig_import_btn = ctk.CTkButton(
            ig_actions,
            text="Import instagram_credentials.json",
            height=34,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_import_instagram_json,
        )
        self.ig_import_btn.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            ig_actions,
            text="Save Instagram",
            height=34,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            text_color="#FFFFFF",
            command=self._on_save_instagram,
        ).pack(side="left", padx=(0, 8))

        self.verify_ig_btn = ctk.CTkButton(
            ig_actions,
            text="Verify Live",
            height=34,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=EMERALD,
            border_width=1,
            border_color=EMERALD,
            command=lambda: self._on_verify_single_account("check_insta"),
        )
        self.verify_ig_btn.pack(side="left")

        self.ig_show_token_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            ig_actions,
            text="Show Token",
            variable=self.ig_show_token_var,
            font=_font(11),
            text_color=INK_MUTED,
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            border_color="#4B6352",
            checkmark_color="#FFFFFF",
            command=self._toggle_ig_token_visibility,
        ).pack(side="right")

        # Card 4: Optional Spare-Account YT Cookies
        ck_body = self._create_card(
            page,
            row=3,
            title="YouTube Download Cookies (Optional)",
            subtitle="Only needed if Kaggle hits YouTube bot-check in Topic Autopilot. Strictly excluded from public ZIP.",
        )

        ck_row = ctk.CTkFrame(ck_body, fg_color="transparent")
        ck_row.grid(row=0, column=0, sticky="ew")

        self.cookies_btn = ctk.CTkButton(
            ck_row,
            text="Load YT cookies.txt",
            height=34,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=AMBER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_load_cookies,
        )
        self.cookies_btn.pack(side="left", padx=(0, 12))

        self.cookies_detail_lbl = ctk.CTkLabel(
            ck_row,
            text="Not loaded (Twitch/Kick URLs work without cookies).",
            font=_font(12),
            text_color=INK_MUTED,
            anchor="w",
        )
        self.cookies_detail_lbl.pack(side="left", fill="x", expand=True)

    # ==========================================================================
    # TAB 2: LAUNCH CODE BUILDER
    # ==========================================================================
    def _build_launch_page(self) -> None:
        page = ctk.CTkFrame(self.left_scroll, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self._pages["launch"] = page

        # Card 1: Source Mode & Topic / Link
        src_body = self._create_card(
            page,
            row=0,
            title="Source Mode & Stream Target",
            subtitle="Pick Topic Autopilot, paste a direct Twitch/Kick/YouTube VOD URL, or preview top streams.",
        )

        self.mode_switch = ctk.CTkSegmentedButton(
            src_body,
            values=["Topic Autopilot", "From Link (URL)", "Preview Top Streams"],
            font=_font(12, "bold"),
            fg_color=TRAY_BG,
            selected_color=INDIGO,
            selected_hover_color=INDIGO_HOVER,
            unselected_color=TRAY_BG,
            unselected_hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            command=self._on_mode_changed,
        )
        self.mode_switch.set("Topic Autopilot")
        self.mode_switch.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self.input_container = ctk.CTkFrame(src_body, fg_color="transparent")
        self.input_container.grid(row=1, column=0, sticky="ew")
        self.input_container.grid_columnconfigure(0, weight=1)

        # Topic Sub-frame
        self.topic_frame = ctk.CTkFrame(self.input_container, fg_color="transparent")
        self.topic_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.topic_frame, text="Target Topic / Niche", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=0, sticky="ew")

        self.topic_entry = ctk.CTkEntry(
            self.topic_frame,
            height=36,
            placeholder_text="e.g. Gaming Highlights, Valorant, Minecraft, Podcast Clips...",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(13),
        )
        self.topic_entry.insert(0, token_manager.DEFAULT_NICHE)
        self.topic_entry.grid(row=1, column=0, pady=(2, 8), sticky="ew")
        self.topic_entry.bind("<KeyRelease>", lambda _e: self._generate_launch_code(quiet=True))

        chips = ctk.CTkFrame(self.topic_frame, fg_color="transparent")
        chips.grid(row=2, column=0, sticky="ew")
        for preset in QUICK_TOPICS:
            ctk.CTkButton(
                chips,
                text=preset,
                width=24,
                height=26,
                corner_radius=13,
                font=_font(11, "bold"),
                fg_color=INDIGO_TINT,
                hover_color=INDIGO_TINT_HOVER,
                text_color=INDIGO,
                command=lambda p=preset: self._set_topic_preset(p),
            ).pack(side="left", padx=(0, 6))

        # URL Sub-frame
        self.url_frame = ctk.CTkFrame(self.input_container, fg_color="transparent")
        self.url_frame.grid_columnconfigure(0, weight=3)
        self.url_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.url_frame, text="Stream / VOD URL (Twitch, Kick, YouTube)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(
            self.url_frame, text="Start Timestamp", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w"
        ).grid(row=0, column=1, sticky="ew")

        self.url_entry = ctk.CTkEntry(
            self.url_frame,
            height=36,
            placeholder_text="https://www.twitch.tv/videos/... or https://kick.com/...",
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.url_entry.grid(row=1, column=0, padx=(0, 8), pady=(2, 0), sticky="ew")
        self.url_entry.bind("<KeyRelease>", lambda _e: self._generate_launch_code(quiet=True))

        self.start_entry = ctk.CTkEntry(
            self.url_frame,
            height=36,
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            text_color=INK_PRIMARY,
            font=_font(12),
        )
        self.start_entry.insert(0, "00:00:00")
        self.start_entry.grid(row=1, column=1, pady=(2, 0), sticky="ew")
        self.start_entry.bind("<KeyRelease>", lambda _e: self._generate_launch_code(quiet=True))

        self.topic_frame.grid(row=0, column=0, sticky="ew")

        # Card 2: AI Clipper & Rendering Parameters
        self.settings_card_frame = ctk.CTkFrame(page, fg_color="transparent")
        self.settings_card_frame.grid(row=1, column=0, sticky="ew")
        self.settings_card_frame.grid_columnconfigure(0, weight=1)

        cfg_body = self._create_card(
            self.settings_card_frame,
            row=0,
            title="AI Clipper, Framing & Schedule",
            subtitle="Configure highlight detection, 9:16 framing layout, scan chunking, and upload pacing.",
        )
        cfg_body.grid_columnconfigure(0, weight=1)
        cfg_body.grid_columnconfigure(1, weight=1)

        opt_style = dict(
            height=34,
            fg_color=INPUT_BG,
            button_color=SOFT_HOVER,
            button_hover_color="#2D3E32",
            text_color=INK_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=INDIGO_TINT,
            dropdown_text_color=INK_PRIMARY,
            font=_font(12),
        )

        ctk.CTkLabel(cfg_body, text="AI Clipper Engine", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=0, column=0, padx=(0, 8), sticky="ew"
        )
        ctk.CTkLabel(cfg_body, text="9:16 Framing Layout", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=0, column=1, padx=(8, 0), sticky="ew"
        )

        self.engine_opt = ctk.CTkOptionMenu(
            cfg_body, values=list(ENGINE_MAP.keys()), command=lambda _: self._generate_launch_code(quiet=True), **opt_style
        )
        self.engine_opt.set("Clips Kitty (Kinetic Captions)")
        self.engine_opt.grid(row=1, column=0, padx=(0, 8), pady=(2, 10), sticky="ew")

        self.template_opt = ctk.CTkOptionMenu(
            cfg_body, values=TEMPLATE_OPTIONS, command=lambda _: self._generate_launch_code(quiet=True), **opt_style
        )
        self.template_opt.set("Auto Smart (Facecam Split or Blur)")
        self.template_opt.grid(row=1, column=1, padx=(8, 0), pady=(2, 10), sticky="ew")

        ctk.CTkLabel(cfg_body, text="Scan Window", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=2, column=0, padx=(0, 8), sticky="ew"
        )
        ctk.CTkLabel(cfg_body, text="Upload Cooldown", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=2, column=1, padx=(8, 0), sticky="ew"
        )

        self.window_opt = ctk.CTkOptionMenu(
            cfg_body, values=list(WINDOW_MAP.keys()), command=lambda _: self._generate_launch_code(quiet=True), **opt_style
        )
        self.window_opt.set("10 Minutes (600s)")
        self.window_opt.grid(row=3, column=0, padx=(0, 8), pady=(2, 10), sticky="ew")

        self.cooldown_opt = ctk.CTkOptionMenu(
            cfg_body, values=list(COOLDOWN_MAP.keys()), command=lambda _: self._generate_launch_code(quiet=True), **opt_style
        )
        self.cooldown_opt.set("10 Minutes (600s)")
        self.cooldown_opt.grid(row=3, column=1, padx=(8, 0), pady=(2, 10), sticky="ew")

        ctk.CTkLabel(cfg_body, text="Max Clips (0 = Continuous)", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=4, column=0, padx=(0, 8), sticky="ew"
        )
        ctk.CTkLabel(cfg_body, text="YouTube Privacy", font=_font(11, "bold"), text_color=INK_MUTED, anchor="w").grid(
            row=4, column=1, padx=(8, 0), sticky="ew"
        )

        self.cycles_opt = ctk.CTkComboBox(
            cfg_body,
            height=34,
            values=["0 (Continuous)", "1", "3", "5", "10", "20"],
            fg_color=INPUT_BG,
            border_color=BORDER_SUBTLE,
            border_width=1,
            button_color=SOFT_HOVER,
            button_hover_color="#2D3E32",
            text_color=INK_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=INDIGO_TINT,
            dropdown_text_color=INK_PRIMARY,
            font=_font(12),
            command=lambda _: self._generate_launch_code(quiet=True),
        )
        self.cycles_opt.set("0 (Continuous)")
        self.cycles_opt.grid(row=5, column=0, padx=(0, 8), pady=(2, 4), sticky="ew")

        self.privacy_opt = ctk.CTkOptionMenu(
            cfg_body, values=["public", "unlisted", "private"], command=lambda _: self._generate_launch_code(quiet=True), **opt_style
        )
        self.privacy_opt.set("public")
        self.privacy_opt.grid(row=5, column=1, padx=(8, 0), pady=(2, 4), sticky="ew")

        # Card 3: Publish Targets & Generate Launch Script CTA
        pub_body = self._create_card(
            page,
            row=2,
            title="Publish Targets & Generate Launch Cell",
            subtitle="Select upload destinations and generate the Kaggle Step 4 execution script.",
        )

        chk_row = ctk.CTkFrame(pub_body, fg_color="transparent")
        chk_row.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self.launch_yt_var = tk.BooleanVar(value=True)
        self.launch_ig_var = tk.BooleanVar(value=False)

        self.launch_yt_chk = ctk.CTkCheckBox(
            chk_row,
            text="YouTube Shorts",
            variable=self.launch_yt_var,
            font=_font(12, "bold"),
            text_color=INK_PRIMARY,
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            border_color="#4B6352",
            checkmark_color="#FFFFFF",
            command=lambda: self._generate_launch_code(quiet=True),
        )
        self.launch_yt_chk.pack(side="left", padx=(0, 20))

        self.launch_ig_chk = ctk.CTkCheckBox(
            chk_row,
            text="Instagram Reels (Optional)",
            variable=self.launch_ig_var,
            font=_font(12, "bold"),
            text_color=INK_PRIMARY,
            fg_color=CORAL,
            hover_color=CORAL_HOVER,
            border_color="#4B6352",
            checkmark_color="#FFFFFF",
            command=lambda: self._generate_launch_code(quiet=True),
        )
        self.launch_ig_chk.pack(side="left")

        ctk.CTkButton(
            pub_body,
            text="Generate Launch Code",
            height=38,
            corner_radius=9,
            font=_font(13, "bold"),
            fg_color=CORAL,
            hover_color=CORAL_HOVER,
            text_color="#FFFFFF",
            command=lambda: self._generate_launch_code(quiet=False),
        ).grid(row=1, column=0, sticky="w")

    # ==========================================================================
    # TAB 3: VERIFY & CLOUD PACKAGE
    # ==========================================================================
    def _build_verify_page(self) -> None:
        page = ctk.CTkFrame(self.left_scroll, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self._pages["verify"] = page

        # Card 1: Live Account Verification
        ver_body = self._create_card(
            page,
            row=0,
            title="Live Account Connectivity Check",
            subtitle="Generate a Kaggle Step 3 check cell or test connected API tokens directly on this PC.",
        )

        chk_row = ctk.CTkFrame(ver_body, fg_color="transparent")
        chk_row.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.verify_yt_var = tk.BooleanVar(value=True)
        self.verify_ig_var = tk.BooleanVar(value=False)

        self.verify_yt_chk = ctk.CTkCheckBox(
            chk_row,
            text="Verify YouTube OAuth",
            variable=self.verify_yt_var,
            font=_font(12, "bold"),
            text_color=INK_PRIMARY,
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            border_color="#4B6352",
            checkmark_color="#FFFFFF",
            command=self._sync_inspector_for_tab,
        )
        self.verify_yt_chk.pack(side="left", padx=(0, 20))

        self.verify_ig_chk = ctk.CTkCheckBox(
            chk_row,
            text="Verify Instagram Reels",
            variable=self.verify_ig_var,
            font=_font(12, "bold"),
            text_color=INK_PRIMARY,
            fg_color=CORAL,
            hover_color=CORAL_HOVER,
            border_color="#4B6352",
            checkmark_color="#FFFFFF",
            command=self._sync_inspector_for_tab,
        )
        self.verify_ig_chk.pack(side="left")

        btn_row = ctk.CTkFrame(ver_body, fg_color="transparent")
        btn_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        self.local_test_btn = ctk.CTkButton(
            btn_row,
            text="Test Live Connection Locally",
            height=36,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=INDIGO,
            hover_color=INDIGO_HOVER,
            text_color="#FFFFFF",
            command=self._on_test_local_accounts,
        )
        self.local_test_btn.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Refresh Kaggle Verify Cell",
            height=36,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_refresh_verify_cell,
        ).pack(side="left")

        self.local_test_lbl = ctk.CTkLabel(
            ver_body,
            text="Local check result: Not tested yet in this session.",
            font=_font(12),
            text_color=INK_MUTED,
            fg_color=INPUT_BG,
            corner_radius=8,
            anchor="w",
            padx=12,
            pady=8,
            wraplength=520,
            justify="left",
        )
        self.local_test_lbl.grid(row=2, column=0, sticky="ew")

        # Card 2: Cloud ZIP Package Builder
        pkg_body = self._create_card(
            page,
            row=1,
            title="Kaggle Cloud Package (StreamClipBot_Cloud.zip)",
            subtitle="Packages engine scripts, agent skills, YuNet face detection model, and your local credentials (if present) using POSIX '/' paths.",
        )

        self.zip_detail_lbl = ctk.CTkLabel(
            pkg_body,
            text="Target: build/StreamClipBot_Cloud.zip",
            font=_font(12),
            text_color=INK_PRIMARY,
            fg_color=INPUT_BG,
            corner_radius=8,
            anchor="w",
            padx=12,
            pady=8,
            wraplength=520,
            justify="left",
        )
        self.zip_detail_lbl.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        guide_text = (
            "Kaggle 0-Home-Data Workflow:\n"
            "  1. Click 'Build StreamClipBot_Cloud.zip' below.\n"
            "  2. Upload build/StreamClipBot_Cloud.zip as a PRIVATE Kaggle Dataset.\n"
            "  3. Create a PRIVATE Kaggle Notebook (Internet ON) and attach the dataset.\n"
            "  4. Copy & run Steps 1 -> 2 -> 3 -> 4 from the terminal inspector on the right."
        )
        ctk.CTkLabel(
            pkg_body,
            text=guide_text,
            font=_font(12),
            text_color=INK_MUTED,
            anchor="w",
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(0, 12))

        pkg_btns = ctk.CTkFrame(pkg_body, fg_color="transparent")
        pkg_btns.grid(row=2, column=0, sticky="ew")

        self.verify_build_zip_btn = ctk.CTkButton(
            pkg_btns,
            text="Build StreamClipBot_Cloud.zip",
            height=38,
            corner_radius=9,
            font=_font(13, "bold"),
            fg_color=CORAL,
            hover_color=CORAL_HOVER,
            text_color="#FFFFFF",
            command=self._on_build_cloud_zip,
        )
        self.verify_build_zip_btn.pack(side="left", padx=(0, 10))

        self.sync_btn = ctk.CTkButton(
            pkg_btns,
            text="Sync credentials/ -> engine/",
            height=38,
            corner_radius=9,
            font=_font(12, "bold"),
            fg_color=SOFT_BG,
            hover_color=SOFT_HOVER,
            text_color=INK_PRIMARY,
            border_width=1,
            border_color=BORDER_SUBTLE,
            command=self._on_sync_credentials,
        )
        self.sync_btn.pack(side="left")

    # ==========================================================================
    # RIGHT INSPECTOR & STATE REFRESH
    # ==========================================================================
    def _refresh_all_state(self, force_ig: bool = False) -> None:
        summary = token_manager.get_credentials_summary()
        self._summary = summary

        yt = summary["youtube"]
        ig = summary["instagram"]
        ck = summary["cookies"]
        br = summary["branding"]
        cz = summary["cloud_zip"]

        # Readiness badge grid updates
        self._set_badge("secrets", "Imported" if yt["has_secrets"] else "Missing", ok=yt["has_secrets"], warn=not yt["has_secrets"])

        if yt["exists"]:
            yt_badge = yt["channel_title"] or "Token Active"
            self._set_badge("youtube", yt_badge, ok=True)
            self.yt_detail_banner.configure(
                text=f"Connected: {yt['connected_label']}  |  Expiry: {yt['expiry_utc']}  |  Refresh: {'Active' if yt['has_refresh'] else 'Missing'}",
                text_color=EMERALD,
                fg_color=EMERALD_TINT,
            )
            yt_chk_txt = f"YouTube Shorts ({yt['custom_url'] or yt['channel_title'] or 'Connected'})"
        else:
            self._set_badge("youtube", "Not Connected", ok=False, warn=True)
            if yt["has_secrets"]:
                self.yt_detail_banner.configure(
                    text="client_secrets.json found — click 'Generate Fresh YouTube Token' to connect your channel.",
                    text_color=AMBER,
                    fg_color=AMBER_TINT,
                )
            else:
                self.yt_detail_banner.configure(
                    text="Not Connected — import client_secrets.json first, then generate your OAuth token.",
                    text_color=INK_MUTED,
                    fg_color=INPUT_BG,
                )
            yt_chk_txt = "YouTube Shorts (Not Connected)"

        self.launch_yt_chk.configure(text=yt_chk_txt)
        self.verify_yt_chk.configure(text=f"Verify {yt_chk_txt.replace('YouTube Shorts', 'YouTube')}")

        if ig["exists"] and ig["has_token"]:
            ig_lbl = f"@{ig['username']}" if ig["username"] else ig["ig_user_id"]
            self._set_badge("instagram", ig_lbl, ok=True)
            self.launch_ig_chk.configure(text=f"Instagram Reels ({ig_lbl})")
            self.verify_ig_chk.configure(text=f"Verify Instagram ({ig_lbl})")
        else:
            self._set_badge("instagram", "Optional", neutral=True)
            self.launch_ig_chk.configure(text="Instagram Reels (Optional)")
            self.verify_ig_chk.configure(text="Verify Instagram Reels (Optional)")

        if ck["exists"]:
            self._set_badge("cookies", f"{ck['entries']} rules", ok=True)
            self.cookies_detail_lbl.configure(
                text=f"Loaded {ck['entries']} cookie rules locally (never added to Cloud ZIP).",
                text_color=EMERALD,
            )
        else:
            self._set_badge("cookies", "Optional", neutral=True)
            self.cookies_detail_lbl.configure(
                text="Not loaded (Twitch/Kick URLs work without cookies).",
                text_color=INK_MUTED,
            )

        if br["exists"]:
            self._set_badge("branding", br["default_niche"], indigo=True)
        else:
            self._set_badge("branding", "Default", neutral=True)

        if cz["exists"]:
            size_kb = max(1, cz["size_bytes"] // 1024)
            self._set_badge("cloud_zip", f"Built ({size_kb} KB)", ok=True)
            self.zip_detail_lbl.configure(
                text=f"Built: build/StreamClipBot_Cloud.zip ({size_kb} KB) — ready for Private Kaggle Dataset upload.",
                text_color=EMERALD,
                fg_color=EMERALD_TINT,
            )
        else:
            self._set_badge("cloud_zip", "Not Built", warn=True)
            self.zip_detail_lbl.configure(
                text="Not built yet. Click 'Build StreamClipBot_Cloud.zip' to generate build/StreamClipBot_Cloud.zip.",
                text_color=INK_MUTED,
                fg_color=INPUT_BG,
            )

        # Populate branding & IG fields cleanly if empty
        if br["exists"]:
            if not self.brand_handle_entry.get().strip() and br["brand_handle"]:
                self.brand_handle_entry.insert(0, br["brand_handle"])
            if not self.brand_footer_entry.get().strip() and br["footer_text"]:
                self.brand_footer_entry.insert(0, br["footer_text"])
            if br["default_niche"]:
                self.brand_niche_combo.set(br["default_niche"])

        ig_form = token_manager.read_instagram_form_values()
        if ig["exists"]:
            if (force_ig or not self.ig_uid_entry.get().strip()) and ig_form["ig_user_id"]:
                self.ig_uid_entry.delete(0, "end")
                self.ig_uid_entry.insert(0, ig_form["ig_user_id"])
            if (force_ig or not self.ig_token_entry.get().strip()) and ig_form["access_token"]:
                self.ig_token_entry.delete(0, "end")
                self.ig_token_entry.insert(0, ig_form["access_token"])
            if (force_ig or not self.ig_username_entry.get().strip()) and ig_form["username"]:
                self.ig_username_entry.delete(0, "end")
                self.ig_username_entry.insert(0, ig_form["username"])
            if (force_ig or not self.ig_name_entry.get().strip()) and ig_form["name"]:
                self.ig_name_entry.delete(0, "end")
                self.ig_name_entry.insert(0, ig_form["name"])
            if (force_ig or not self.ig_page_entry.get().strip()) and ig_form["page_id"]:
                self.ig_page_entry.delete(0, "end")
                self.ig_page_entry.insert(0, ig_form["page_id"])
            ig_label = f"@{ig['username']}" if ig["username"] else ig["ig_user_id"]
            self.ig_detail_banner.configure(
                text=f"Saved locally: {ig_label}  |  Token: {len(ig_form['access_token'])} chars",
                text_color=EMERALD,
                fg_color=EMERALD_TINT,
            )
        else:
            self.ig_detail_banner.configure(
                text="Not configured yet — import instagram_credentials.json or fill fields above.",
                text_color=INK_MUTED,
                fg_color=INPUT_BG,
            )

        # Overall readiness pill
        if yt["exists"] and cz["exists"]:
            self.readiness_pill.configure(text="Ready for Kaggle", fg_color=EMERALD_TINT, text_color=EMERALD)
        elif yt["exists"] or cz["exists"]:
            self.readiness_pill.configure(text="Partial Setup", fg_color=AMBER_TINT, text_color=AMBER)
        else:
            self.readiness_pill.configure(text="Onboarding", fg_color=INDIGO_TINT, text_color=INDIGO)

        self._sync_inspector_for_tab()

    def _set_badge(
        self,
        key: str,
        text: str,
        ok: bool = False,
        warn: bool = False,
        neutral: bool = False,
        indigo: bool = False,
    ) -> None:
        lbl = self._badge_labels.get(key)
        if not lbl:
            return
        color = EMERALD if ok else (AMBER if warn else (INDIGO if indigo else INK_MUTED))
        lbl.configure(text=text, text_color=color)

    def _sync_inspector_for_tab(self) -> None:
        if self._active_tab == "setup":
            self.inspector_title_lbl.configure(text="Kaggle Setup Cells (Steps 1–2)")
            self.inspector_sub_lbl.configure(text="Paste Step 1 once per Kaggle session, then inject your token & config.")
            self.inspector_switcher.configure(
                values=["Step 1: Bootstrap", "Step 2: Token & Config", "Optional: YT Cookies"]
            )
            self.inspector_switcher.set(self._setup_cell_mode)
            self.inspector_switcher.pack(side="left", padx=4, pady=4)
            self.terminal_mode_pill.configure(text="SETUP CELL")
            self._render_setup_code()
        elif self._active_tab == "launch":
            self.inspector_title_lbl.configure(text="Kaggle Launch Script (Step 4)")
            self.inspector_sub_lbl.configure(text="Live-generated from your Launch Code Builder controls on the left.")
            self.inspector_switcher.pack_forget()
            self.terminal_mode_pill.configure(text=f"LAUNCH • {self.mode_switch.get().upper()}")
            self._generate_launch_code(quiet=True)
        else:
            self.inspector_title_lbl.configure(text="Verify & Cloud Package Inspector")
            self.inspector_sub_lbl.configure(text="Copy Kaggle Step 3 verification cell or inspect Cloud ZIP manifest.")
            self.inspector_switcher.configure(values=["Step 3: Verify Cell", "Cloud ZIP Manifest"])
            self.inspector_switcher.set(self._verify_inspector_mode)
            self.inspector_switcher.pack(side="left", padx=4, pady=4)
            self.terminal_mode_pill.configure(text="VERIFY / ZIP")
            self._render_verify_inspector()

    def _on_inspector_switch(self, value: str) -> None:
        if self._active_tab == "setup":
            self._setup_cell_mode = value
            self._render_setup_code()
        elif self._active_tab == "verify":
            self._verify_inspector_mode = value
            self._render_verify_inspector()

    def _render_setup_code(self) -> None:
        mode = self._setup_cell_mode
        if "Step 1" in mode:
            code = code_templates.build_kaggle_bootstrap_code()
        elif "Cookies" in mode:
            code = code_templates.build_cookies_injection_code(token_manager.read_cookies_raw())
        else:
            code = code_templates.build_token_injection_code(
                token_raw=token_manager.read_token_raw(),
                config_raw=token_manager.read_config_raw(),
            )
        self._set_textbox(self.code_textbox, code)

    def _render_verify_inspector(self) -> None:
        if self._verify_inspector_mode == "Cloud ZIP Manifest":
            if self._last_zip_report:
                manifest_text = json.dumps(self._last_zip_report, indent=2)
            else:
                cz = self._summary.get("cloud_zip", {})
                manifest_text = json.dumps(
                    {
                        "zip_path": cz.get("path", token_manager.DIST_ZIP_PATH),
                        "exists": cz.get("exists", False),
                        "size_bytes": cz.get("size_bytes", 0),
                        "note": "Click 'Build StreamClipBot_Cloud.zip' to generate and inspect the full POSIX archive manifest.",
                    },
                    indent=2,
                )
            self._set_textbox(self.code_textbox, manifest_text)
            return

        yt = self._summary.get("youtube", {})
        ig = self._summary.get("instagram", {})
        yt_label = yt.get("connected_label") if yt.get("exists") else "YouTube"
        ig_label = ig.get("connected_label") if ig.get("exists") else "Instagram"
        code = code_templates.build_verify_code(
            verify_yt=self.verify_yt_var.get(),
            verify_insta=self.verify_ig_var.get(),
            yt_label=yt_label or "YouTube",
            ig_label=ig_label or "Instagram",
        )
        self._set_textbox(self.code_textbox, code)

    # ==========================================================================
    # EVENT HANDLERS: SETUP & ACCOUNTS
    # ==========================================================================
    def _on_import_client_secrets(self) -> None:
        if self._is_busy:
            return
        file_path = filedialog.askopenfilename(
            title="Select Google Cloud OAuth client_secrets.json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not file_path:
            return
        ok, msg = token_manager.import_client_secrets(file_path)
        self._set_status(msg, is_error=not ok)
        self._refresh_all_state()

    def _on_generate_fresh_token(self) -> None:
        if self._is_busy:
            return
        self._last_oauth_url = ""
        self._set_busy(True, "Opening browser for Google OAuth consent... Complete sign-in in your browser.")

        def _on_auth_url(url: str) -> None:
            def _show_fallback() -> None:
                self._last_oauth_url = url
                self.yt_fallback_row.grid(row=2, column=0, sticky="w", pady=(8, 0))
                self._set_status(
                    "Browser OAuth opened — if browser didn't launch, click 'Open Browser Manually' or 'Copy OAuth Link'."
                )
            self.after(0, _show_fallback)

        def _worker() -> None:
            ok, msg, _ = token_manager.generate_fresh_youtube_token(on_auth_url=_on_auth_url)
            self.after(0, lambda: self._on_oauth_finished(ok, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_oauth_finished(self, ok: bool, msg: str) -> None:
        try:
            self.yt_fallback_row.grid_forget()
        except Exception:
            pass
        if ok:
            self._setup_cell_mode = "Step 2: Token & Config"
        self._set_busy(False, msg, is_error=not ok)
        self._refresh_all_state()

    def _on_open_oauth_url(self) -> None:
        if self._last_oauth_url:
            opened = token_manager.open_oauth_url_in_browser(self._last_oauth_url)
            self._set_status(
                "Opened OAuth consent URL in default browser."
                if opened
                else "Could not open browser automatically — use Copy OAuth Link.",
                is_error=not opened,
            )

    def _on_copy_oauth_url(self) -> None:
        if self._last_oauth_url:
            self.clipboard_clear()
            self.clipboard_append(self._last_oauth_url)
            self._set_status("Copied Google OAuth URL to clipboard — paste it into any browser.")

    def _on_save_branding(self) -> None:
        if self._is_busy:
            return
        handle = self.brand_handle_entry.get().strip()
        footer = self.brand_footer_entry.get().strip()
        niche = self.brand_niche_combo.get().strip() or token_manager.DEFAULT_NICHE
        ok, msg = token_manager.save_branding_config(handle, footer, niche)
        if ok and niche:
            self.topic_entry.delete(0, "end")
            self.topic_entry.insert(0, niche)
            self._setup_cell_mode = "Step 2: Token & Config"
        self._set_status(msg, is_error=not ok)
        self._refresh_all_state()

    def _toggle_ig_token_visibility(self) -> None:
        self.ig_token_entry.configure(show="" if self.ig_show_token_var.get() else "*")

    def _on_save_instagram(self) -> None:
        if self._is_busy:
            return
        ok, msg = token_manager.save_instagram_credentials(
            ig_user_id=self.ig_uid_entry.get(),
            access_token=self.ig_token_entry.get(),
            username=self.ig_username_entry.get(),
            name=self.ig_name_entry.get(),
            page_id=self.ig_page_entry.get(),
        )
        self._set_status(msg, is_error=not ok)
        self._refresh_all_state()
        if ok:
            self._on_verify_single_account("check_insta")

    def _on_import_instagram_json(self) -> None:
        if self._is_busy:
            return
        file_path = filedialog.askopenfilename(
            title="Select Instagram Graph API instagram_credentials.json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not file_path:
            return
        ok, msg = token_manager.import_instagram_credentials(file_path)
        self._set_status(msg, is_error=not ok)
        self._refresh_all_state(force_ig=True)
        if ok:
            self._on_verify_single_account("check_insta")

    def _on_verify_single_account(self, action: str) -> None:
        if self._is_busy:
            return
        label = "YouTube" if action == "check_auth" else "Instagram"
        self._set_busy(True, f"Verifying {label} connection live...")

        def _worker() -> None:
            res = token_manager.test_local_account(action)
            if action == "check_auth":
                if res.get("ok") and res["data"].get("connected"):
                    ch = res["data"].get("channel") or {}
                    msg = f"YouTube verified live: {ch.get('title', 'Connected').strip()}"
                    ok = True
                else:
                    msg = "YouTube not connected (missing or expired token.json)."
                    ok = False
            else:
                if res.get("ok") and res["data"].get("connected"):
                    acc = res["data"].get("account") or {}
                    msg = f"Instagram verified live: @{acc.get('username', 'connected')} ({acc.get('followers_count', 0)} followers)"
                    ok = True
                else:
                    err = res.get("data", {}).get("error") or res.get("error") or "Verification failed"
                    msg = f"Instagram verification failed: {err}"
                    ok = False
            self.after(0, lambda: self._on_single_verify_done(action, ok, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_single_verify_done(self, action: str, ok: bool, msg: str) -> None:
        if action == "check_insta":
            self.ig_detail_banner.configure(
                text=msg,
                text_color=EMERALD if ok else CRIMSON,
                fg_color=EMERALD_TINT if ok else CRIMSON_TINT,
            )
        self._set_busy(False, msg, is_error=not ok)
        self._refresh_all_state()

    def _on_load_cookies(self) -> None:
        if self._is_busy:
            return
        file_path = filedialog.askopenfilename(
            title="Select Netscape YouTube cookies.txt (Spare Account)",
            filetypes=[("Text cookie files", "*.txt"), ("All files", "*.*")],
        )
        if not file_path:
            return
        ok, msg = token_manager.save_cookies_from_file(file_path)
        if ok:
            self._setup_cell_mode = "Optional: YT Cookies"
        self._set_status(msg, is_error=not ok)
        self._refresh_all_state()

    # ==========================================================================
    # EVENT HANDLERS: LAUNCH CODE BUILDER
    # ==========================================================================
    def _on_mode_changed(self, value: str) -> None:
        if value == "From Link (URL)":
            self.topic_frame.grid_forget()
            self.url_frame.grid(row=0, column=0, sticky="ew")
        else:
            self.url_frame.grid_forget()
            self.topic_frame.grid(row=0, column=0, sticky="ew")

        if value == "Preview Top Streams":
            self.settings_card_frame.grid_forget()
            self.launch_yt_chk.configure(state="disabled")
            self.launch_ig_chk.configure(state="disabled")
        else:
            self.settings_card_frame.grid(row=1, column=0, sticky="ew")
            self.launch_yt_chk.configure(state="normal")
            self.launch_ig_chk.configure(state="normal")

        if self._active_tab == "launch":
            self.terminal_mode_pill.configure(text=f"LAUNCH • {value.upper()}")
        self._generate_launch_code(quiet=True)

    def _set_topic_preset(self, preset: str) -> None:
        self.topic_entry.delete(0, "end")
        self.topic_entry.insert(0, preset)
        self._generate_launch_code(quiet=False)

    def _generate_launch_code(self, quiet: bool = False) -> None:
        mode_ui = self.mode_switch.get()
        if mode_ui == "Topic Autopilot":
            mode = "auto_topic"
        elif mode_ui == "From Link (URL)":
            mode = "loop"
        else:
            mode = "search_topic"

        topic = self.topic_entry.get().strip()
        stream_url = self.url_entry.get().strip()
        start_time = self.start_entry.get().strip() or "00:00:00"

        if not quiet:
            if mode in ("auto_topic", "search_topic") and not topic:
                self._set_status("Enter a Topic or Niche first (e.g. Gaming Highlights).", is_error=True)
                return
            if mode == "loop" and not stream_url:
                self._set_status("Paste a Twitch, Kick, or YouTube Stream / VOD URL first.", is_error=True)
                return

        if mode == "loop" and not stream_url:
            stream_url = "https://www.twitch.tv/videos/PASTE_VOD_ID"

        try:
            raw_c = self.cycles_opt.get().strip().split()[0]
            max_cycles = max(0, int(raw_c))
        except (ValueError, IndexError):
            max_cycles = 0

        code = code_templates.build_launch_code(
            mode=mode,
            topic=topic or token_manager.DEFAULT_NICHE,
            stream_url=stream_url,
            start_time=start_time,
            engine_key=ENGINE_MAP.get(self.engine_opt.get(), "clips_kitty"),
            template_label=self.template_opt.get(),
            window_sec=WINDOW_MAP.get(self.window_opt.get(), 600),
            cooldown_sec=COOLDOWN_MAP.get(self.cooldown_opt.get(), 600),
            max_cycles=max_cycles,
            privacy=self.privacy_opt.get(),
            upload_yt=self.launch_yt_var.get(),
            upload_insta=self.launch_ig_var.get(),
            config_raw=token_manager.read_config_raw(),
        )
        if self._active_tab == "launch":
            self._set_textbox(self.code_textbox, code)
        if not quiet:
            self._set_status(f"Generated Kaggle launch cell for [{mode_ui}].")

    # ==========================================================================
    # EVENT HANDLERS: VERIFY & CLOUD PACKAGE
    # ==========================================================================
    def _on_refresh_verify_cell(self) -> None:
        self._verify_inspector_mode = "Step 3: Verify Cell"
        self._sync_inspector_for_tab()
        self._set_status("Verification cell updated and ready to copy.")

    def _on_test_local_accounts(self) -> None:
        if self._is_busy:
            return
        check_yt = self.verify_yt_var.get()
        check_ig = self.verify_ig_var.get()
        if not check_yt and not check_ig:
            self._set_status("Select YouTube and/or Instagram to run a local test.", is_error=True)
            return

        self._set_busy(True, "Testing live account credentials locally...")
        self.local_test_lbl.configure(text="Testing live connection...", text_color=INDIGO, fg_color=INDIGO_TINT)

        def _worker() -> None:
            parts = []
            all_ok = True
            if check_yt:
                r_yt = token_manager.test_local_account("check_auth")
                if r_yt.get("ok") and r_yt["data"].get("connected"):
                    ch = r_yt["data"].get("channel") or {}
                    parts.append(
                        f"YouTube: OK ({ch.get('title', 'Connected').strip()} • {ch.get('video_count', '?')} videos)"
                    )
                else:
                    all_ok = False
                    parts.append("YouTube: NOT CONNECTED (missing or expired token)")
            if check_ig:
                r_ig = token_manager.test_local_account("check_insta")
                if r_ig.get("ok") and r_ig["data"].get("connected"):
                    acc = r_ig["data"].get("account") or {}
                    parts.append(
                        f"Instagram: OK (@{acc.get('username', 'connected')} • {acc.get('media_count', '?')} posts)"
                    )
                else:
                    all_ok = False
                    err = r_ig.get("data", {}).get("error") or r_ig.get("error") or "Error"
                    parts.append(f"Instagram: FAILED ({err})")
            summary = "  |  ".join(parts)
            self.after(0, lambda: self._on_local_test_done(all_ok, summary))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_local_test_done(self, all_ok: bool, summary: str) -> None:
        self.local_test_lbl.configure(
            text=summary,
            text_color=EMERALD if all_ok else CRIMSON,
            fg_color=EMERALD_TINT if all_ok else CRIMSON_TINT,
        )
        self._set_busy(False, summary, is_error=not all_ok)

    def _on_sync_credentials(self) -> None:
        if self._is_busy:
            return
        count, _ = token_manager.sync_all_credentials()
        self._refresh_all_state()
        self._set_status(f"Synced {count} credential file(s) from credentials/ into engine/.")

    def _on_build_cloud_zip(self) -> None:
        if self._is_busy:
            return
        self._set_busy(True, "Building portable StreamClipBot_Cloud.zip with POSIX paths...")

        def _worker() -> None:
            try:
                token_manager.sync_all_credentials()
                report = token_manager.build_cloud_zip_detailed()
                self.after(0, lambda: self._on_build_zip_done(True, report, ""))
            except Exception as exc:
                self.after(0, lambda: self._on_build_zip_done(False, None, str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_build_zip_done(self, ok: bool, report: Optional[Dict[str, Any]], err: str) -> None:
        if ok and report is not None:
            self._last_zip_report = report
            size_kb = max(1, report["size_bytes"] // 1024)
            cred_count = len(report.get("included_credentials", []))
            warn_note = f" ({len(report['warnings'])} warning(s) — check Manifest)" if report.get("warnings") else ""
            msg = (
                f"Built StreamClipBot_Cloud.zip ({size_kb} KB, {report['file_count']} files, "
                f"{cred_count} credential file(s)){warn_note}."
            )
            if self._active_tab == "verify":
                self._verify_inspector_mode = "Cloud ZIP Manifest"
            self._set_busy(False, msg, is_error=False)
            self._refresh_all_state()
        else:
            self._set_busy(False, f"Cloud ZIP build failed: {err}", is_error=True)

    # ==========================================================================
    # SHARED HELPERS
    # ==========================================================================
    def _set_textbox(self, box: ctk.CTkTextbox, content: str) -> None:
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", content)

    def _copy_inspector_code(self) -> None:
        text = self.code_textbox.get("1.0", "end").strip()
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        self.copy_inspector_btn.configure(text="Copied!", fg_color=INDIGO, hover_color=INDIGO_HOVER)
        self._set_status("Copied to clipboard — ready to paste into Kaggle.")
        self.after(
            1800,
            lambda: self.copy_inspector_btn.configure(
                text="Copy Code", fg_color=EMERALD, hover_color=EMERALD_HOVER
            ),
        )

    def _set_busy(self, busy: bool, message: str, is_error: bool = False) -> None:
        self._is_busy = busy
        state = "disabled" if busy else "normal"
        for btn in (
            self.header_build_zip_btn,
            self.import_secrets_btn,
            self.gen_token_btn,
            self.cookies_btn,
            self.local_test_btn,
            self.verify_build_zip_btn,
            self.sync_btn,
        ):
            btn.configure(state=state)

        if busy:
            self.progress_bar.grid()
            self.progress_bar.start()
        else:
            self.progress_bar.stop()
            self.progress_bar.grid_remove()
        self._set_status(message, is_error=is_error)

    def _set_status(self, message: str, is_error: bool = False) -> None:
        upper = message.upper()
        if is_error:
            color = CRIMSON
        elif any(k in upper for k in ("CONNECTED", "BUILT", "COPIED", "SAVED", "IMPORTED", "LOADED", "SYNCED")):
            color = EMERALD
        else:
            color = INK_MUTED
        self.status_label.configure(text=message, text_color=color)

    def _open_repo_folder(self) -> None:
        try:
            os.startfile(token_manager.REPO_ROOT)
        except Exception as exc:
            self._set_status(f"Could not open repository folder: {exc}", is_error=True)


if __name__ == "__main__":
    app = KaggleStudioApp()
    app.mainloop()
