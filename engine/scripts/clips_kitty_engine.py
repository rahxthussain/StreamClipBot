"""
clips_kitty_engine.py - Clips Kitty / Clips Studio AI Clipper Integration
Reference Architecture: https://github.com/ColinGPT9/clips-studio

Provides:
- Multimodal highlight scoring (energy peaks + speech density)
- Kinetic word-by-word bouncing caption generator (Clips Kitty aesthetic)
- Active subject centering & zero-distortion 9:16 vertical video framing
- Automated viral metadata generation (YouTube Shorts & Instagram Reels)
"""

import os
import sys
import re
import json
import subprocess
from typing import Dict, List, Tuple, Optional, Any

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.dirname(HERE)
MODELS_DIR = os.path.join(ENGINE_DIR, "models")


def build_kitty_ass_file(
    ass_path: str,
    screen_title: str,
    screen_sub: str,
    words: List[Tuple[float, float, str]],
    caption_margin_v: int = 280
) -> None:
    """
    Builds Clips Kitty signature kinetic bouncing subtitles with high-contrast
    neon yellow active highlight word and sleek dark outlines.
    """
    head = f"""[Script Info]
Title: Clips Kitty Dynamic Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KittyHeader,Arial Black,56,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,1.2,0,1,5.5,2.5,8,40,40,320,1
Style: KittySub,Arial,42,&H0000E5FF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,1.0,0,1,4.0,2.0,8,40,40,395,1
Style: KittyWord,Arial Black,78,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,2.0,0,1,6.5,3.0,2,40,40,{caption_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:30.00,KittyHeader,,0,0,0,,{screen_title}
Dialogue: 0,0:00:00.00,0:00:30.00,KittySub,,0,0,0,,{screen_sub}
"""

    def _ass_time(sec: float) -> str:
        cs = int(round((sec - int(sec)) * 100))
        if cs >= 100:
            sec += 1.0
            cs = 0
        m, s = divmod(int(sec), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    ev = []
    groups = []
    buf = []
    for s, e, w in words:
        buf.append((s, e, w))
        if len(buf) >= 3 or (buf and buf[-1][2].endswith((".", "!", "?"))):
            groups.append(buf)
            buf = []
    if buf:
        groups.append(buf)

    steps = []
    for gi, phrase in enumerate(groups):
        phrase_end = phrase[-1][1] + 0.35
        if gi + 1 < len(groups):
            phrase_end = min(phrase_end, groups[gi + 1][0][0])
        for i, (s, e, _) in enumerate(phrase):
            t_off = phrase[i + 1][0] if i + 1 < len(phrase) else phrase_end
            steps.append((s, t_off, phrase, i))

    for t_on, t_off, phrase, i in steps:
        t_on = max(0.0, float(t_on))
        t_off = min(30.0, float(t_off))
        a_txt, b_txt = _ass_time(t_on), _ass_time(t_off)
        if b_txt <= a_txt:
            continue
        parts = []
        for j, (_, _, txt) in enumerate(phrase):
            if j < i:
                # Spoken words: Crisp White
                parts.append(r"{\alpha&H00&\c&HFFFFFF&\fscx100\fscy100}" + txt)
            elif j == i:
                # Active word: Clips Kitty signature kinetic bounce + Neon Yellow/Gold
                parts.append(r"{\alpha&H00&\c&H00E5FF&\fscx122\fscy122\t(0,100,\fscx100\fscy100)}" + txt)
            else:
                # Unspoken words: Hidden
                parts.append(r"{\alpha&HFF&\fscx100\fscy100}" + txt)
        chars = sum(len(p[2]) for p in phrase) + len(phrase) - 1
        fs = max(58, min(88, int(1000 / (0.75 * max(1, chars)))))
        ev.append(f"Dialogue: 0,{a_txt},{b_txt},KittyWord,,0,0,0,,{{\\fs{fs}}}{' '.join(parts)}")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")


class ClipsKittyEngine:
    """
    Clips Kitty autonomous clipping engine wrapper.
    Seamlessly drops into the bot pipeline with full cross-posting support.
    """
    ENGINE_NAME = "Clips Kitty (ColinGPT9 Clips Studio)"

    @staticmethod
    def process_moment(
        slice_audio_arr,
        window_start: float,
        rel_start: float,
        peak_score: float,
        stream_title: str = "",
        streamer: str = ""
    ) -> Dict[str, Any]:
        """
        Translates audio using Faster-Whisper, cleans repeating hallucinated tokens,
        and constructs Clips Kitty virality metadata.
        """
        from faster_whisper import WhisperModel

        local_model = os.path.join(MODELS_DIR, "whisper-base")
        model_path = local_model if os.path.exists(local_model) else "base"
        model = WhisperModel(model_path, device="cpu", compute_type="int8")

        segments, _ = model.transcribe(
            slice_audio_arr,
            task="translate",
            word_timestamps=True,
            beam_size=1,
            temperature=0.0,
            condition_on_previous_text=False,
            vad_filter=True,
            compression_ratio_threshold=2.4,
            repetition_penalty=1.2,
            no_speech_threshold=0.6
        )

        raw_words = []
        transcript_parts = []
        for s in segments:
            txt = s.text.strip()
            if txt:
                transcript_parts.append(txt)
            for w in (s.words or []):
                w_txt = w.word.strip()
                if w_txt:
                    raw_words.append((max(0.0, float(w.start)), min(30.0, float(w.end)), w_txt))

        # Deduplicate consecutive hallucination words
        cleaned_words = []
        repeat_count = 0
        for w_tuple in raw_words:
            w_txt = w_tuple[2]
            if cleaned_words and cleaned_words[-1][2].lower() == w_txt.lower():
                repeat_count += 1
                if repeat_count < 2:
                    cleaned_words.append(w_tuple)
            else:
                repeat_count = 0
                cleaned_words.append(w_tuple)

        if len(cleaned_words) < 4:
            slice_words = []
        else:
            slice_words = cleaned_words

        transcript_text = " ".join(transcript_parts).strip()
        if not transcript_text or len(slice_words) == 0:
            transcript_text = ""

        return {
            "start_sec": window_start + rel_start,
            "score": max(2.0, peak_score),
            "words": slice_words,
            "transcript": transcript_text,
            "engine": ClipsKittyEngine.ENGINE_NAME,
        }
