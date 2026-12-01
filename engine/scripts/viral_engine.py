"""
viral_engine.py - Autonomous YouTube Shorts Virality Engine
Powered by 'youtube-agent-skill' (Jake Schincariol)

Integrates:
- 21 Hook Formulas (hooks.json)
- Hook Scoring Heuristic (hookscore.py): Specificity, Address, Stakes, Curiosity, Brevity
- YouTube Title & Packaging Linter (title.py): Mobile cut safety (<40 chars), non-duplication
- Edit Decision / Retention Logic (deadair.py): Eliminating dead gaps & filler openings
- Algorithmic Search & Tag Optimization (yt-seo)
"""

import os
import sys
import re
from typing import Dict, List, Tuple, Optional

try:
    from . import bot_config
except ImportError:
    import bot_config

HERE = os.path.dirname(os.path.abspath(__file__))
BOT_ROOT = bot_config.ENGINE_DIR
SKILLS_DIR = os.path.join(BOT_ROOT, "skills", "youtube-agent-skill", "skills")

# Dynamically link the youtube-agent-skill modules
if os.path.exists(SKILLS_DIR):
    sys.path.append(os.path.join(SKILLS_DIR, "yt-script"))
    sys.path.append(os.path.join(SKILLS_DIR, "yt-package"))
    sys.path.append(os.path.join(SKILLS_DIR, "yt-edit"))
    sys.path.append(os.path.join(SKILLS_DIR, "yt-viral"))

try:
    import hookscore
except ImportError:
    hookscore = None

try:
    import title as title_linter
except ImportError:
    title_linter = None


def clean_text(t: str) -> str:
    """Removes special formatting and punctuation."""
    return re.sub(r"[{}\\]", "", t).strip()


def check_dead_air_and_filler(words: List[Tuple[float, float, str]], max_opening_gap: float = 0.85) -> Dict:
    """
    Evaluates whether the opening of the clip has dead air or filler words that leak retention.
    Inspired by yt-edit/deadair.py.
    """
    if not words:
        return {"pass": False, "opening_gap": 99.0, "filler_start": True, "word_count": 0}

    first_word_time = words[0][0]
    first_word_text = words[0][2].lower().strip(".,!?:;")

    filler_words = {"um", "uh", "er", "ah", "basically", "so", "like", "actually", "hey", "welcome"}
    has_filler = first_word_text in filler_words

    gap_ok = first_word_time <= max_opening_gap
    passed = gap_ok and not has_filler

    return {
        "pass": passed,
        "opening_gap": round(first_word_time, 2),
        "filler_start": has_filler,
        "word_count": len(words),
    }


def clean_title_noise(title: str) -> str:
    t = re.sub(r"\[.*?\]|\(.*?\)", "", title)
    t = re.sub(r"#\w+", "", t)
    t = re.sub(r"\b(4K|PS5|PRO|1080p|60FPS|No Commentary|Full Game|Walkthrough|Gameplay|Part \d+|Episode \d+|#\d+)\b", "", t, flags=re.I)
    t = re.sub(r"\s*[|:–-]\s*$", "", t)
    t = re.sub(r"^\s*[|:–-]\s*", "", t)
    return " ".join(t.split()).strip()


def _detect_game_context(transcript_text: str, stream_title: str = "", channel_niche: str = "") -> Tuple[bool, bool, str]:
    """Detect whether the stream/clip context explicitly references GTA 6 or GTA."""
    context_low = f"{stream_title} {transcript_text} {channel_niche}".lower()
    is_gta6 = bool(re.search(r"\b(gta\s*6|gta\s*vi|grand theft auto\s*(?:vi|6)|vice city|lucia|jason)\b", context_low))
    is_gta = is_gta6 or bool(re.search(r"\b(gta\s*5|gta\s*v|gtav|gta\s*online|gta\s*rp|grand theft auto|los santos)\b", context_low))
    game_label = "GTA 6" if is_gta6 else ("GTA" if is_gta else "")
    return is_gta6, is_gta, game_label


def generate_candidate_hooks(
    transcript_text: str,
    stream_title: str = "",
    streamer: str = "",
    channel_niche: str = "",
) -> List[Dict]:
    """
    Creates dynamic candidate hooks tailored to the exact spoken clip content,
    video title, and streamer, ensuring captions and titles strictly match
    what is happening inside the video.
    """
    clean_t = clean_title_noise(stream_title)
    low_title = stream_title.lower()
    low_text = transcript_text.lower()

    is_gta6, is_gta, game_label = _detect_game_context(transcript_text, stream_title, channel_niche)
    in_game = f" in {game_label}" if game_label else ""
    game_prefix = f"{game_label} " if game_label else ""
    tag_prefix = f"{game_label} " if game_label else "Gaming "

    # Determine actor
    actor = streamer.strip() if streamer and streamer.lower() not in ("unknown", "unknown streamer", "") else "HE"
    actor_upper = actor.upper()

    # Prioritize what is ACTUALLY being spoken and happening in the 30-second clip!
    has_driving_bicker = bool(re.search(r'\b(who was gonna drive|wanted to drive|drives like|let me drive|give me the keys|drive like|driving like)\b', low_text))
    has_funny_roast = bool(re.search(r'\b(crazy|bitch|roast|arguing|bickering|abuela|cataract|fucking|shut up|idiot|mean|messing around|you think|bro why|stop it|funny|joke|laugh|laughing)\b', low_text))
    has_police = bool(re.search(r'\b(police|cops?|arrested|busted|sirens?|5 stars?|five stars|swat|chased by (the )?cops|fbi|wanted level)\b', low_text))
    has_stole_car = bool(re.search(r'\b(steal (the|a) car|stole (the|a) car|carjacking|stealing (the|a) car|stolen car)\b', low_text))
    has_combat = bool(re.search(r'\b(shoot|shooting|gunfight|guns?|sniper|headshot|bullets?|rocket|rpg|firefight|aiming|killed)\b', low_text))
    has_crash = bool(re.search(r'\b(crash|crashed|wreck|accident|flew out|windshield|explosion|exploded|boom|wasted|died|disaster)\b', low_text))
    has_npc_glitch = bool(re.search(r'\b(glitch|bug|unhinged npc|what is this|flying car|look at him|what is happening|ragdoll)\b', low_text))
    has_physics = bool(re.search(r'\b(physics|comparison|details?|graphics|water effects?|gta 5 vs|next-gen)\b', low_text + " " + low_title))
    has_first = bool(re.search(r'\b(first day|welcome to vice city|first time playing|lucia|jason|prison release)\b', low_text + " " + low_title))

    candidates = []

    if has_driving_bicker or (has_funny_roast and bool(re.search(r'\b(drive|car)\b', low_text))):
        candidates.append({
            "formula_target": "The Roast",
            "screen_title": r"{\c&H00FFFF&}THEY CANNOT STOP ARGUING{\c&HFFFFFF&} 😂💀",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} ROASTED HIS DRIVING SKILLS{{\c&HFFFFFF&}} 😭",
            "raw_hook": f"Why is {actor} roasting his driving like an old grandma{in_game}?",
            "yt_title": f"{actor} Driving Got Totally Exposed 😂 #Shorts",
            "topic_tag": f"{tag_prefix}Funny",
            "custom_desc": f"{actor} and his crew were arguing over who was gonna drive and it turned into the most hilarious roast 😂\n\nWhat would you have done in this situation? Drop a comment below! 👇",
            "ig_body": f"{actor} Driving Got Totally Exposed 😂💀\n\nDid you hear that roast at the end?! Drop your reaction below! 👇",
            "ig_extra_tags": ["funny"],
        })
        candidates.append({
            "formula_target": "The Direct Address",
            "screen_title": r"{\c&H00FFFF&}HE REFUSED TO LET HIM DRIVE{\c&HFFFFFF&} 🏎️💀",
            "screen_sub": rf"{{\c&H00E5FF&}}THE DIALOGUE{(' IN ' + game_label) if game_label else ''} IS UNREAL{{\c&HFFFFFF&}} 😂",
            "raw_hook": f"Do you realize how savage the dialogue is between characters{in_game}?",
            "yt_title": f"{game_prefix}Dialogue is Totally Unhinged 😂 #Shorts" if game_prefix else "This Dialogue is Totally Unhinged 😂 #Shorts",
            "topic_tag": f"{tag_prefix}Funny",
            "custom_desc": f"The dialogue{in_game} is out of this world 😂\n\nDrop a comment below with your favorite moment! 👇",
            "ig_body": f"{game_prefix}Dialogue is Totally Unhinged 😂💀\n\nDrop your reaction below! 👇" if game_prefix else "This Dialogue is Totally Unhinged 😂💀\n\nDrop your reaction below! 👇",
            "ig_extra_tags": ["funny"],
        })
    elif has_funny_roast:
        candidates.append({
            "formula_target": "The Roast",
            "screen_title": r"{\c&H00FFFF&}HE ROASTED HIS WHOLE LIFE{\c&HFFFFFF&} 😭💀",
            "screen_sub": rf"{{\c&H00E5FF&}}THE DIALOGUE{(' IN ' + game_label) if game_label else ''} IS UNREAL{{\c&HFFFFFF&}} 😂",
            "raw_hook": f"Why did {actor} roast him so hard in the middle of this moment?",
            "yt_title": f"{actor} Argument Got Out of Hand 😂 #Shorts",
            "topic_tag": f"{tag_prefix}Funny",
            "custom_desc": f"This argument with {actor} got completely out of hand 😂\n\nDrop a comment below! 👇",
            "ig_body": f"{actor} Argument Got Out of Hand 😂💀\n\nDrop your reaction below! 👇",
            "ig_extra_tags": ["funny"],
        })
    elif has_police:
        candidates.append({
            "formula_target": "The Warning",
            "screen_title": rf"{{\c&H00FFFF&}}POLICE CAUGHT HIM RED HANDED{{\c&HFFFFFF&}} 🚨💀",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} COULD NOT ESCAPE THE COPS{{\c&HFFFFFF&}}",
            "raw_hook": f"Stop what you are doing before the cops surround {actor}{in_game}?",
            "yt_title": f"{actor} Got Busted{in_game} 💀 #Shorts",
            "topic_tag": f"{tag_prefix}Police",
            "custom_desc": f"The cops caught {actor} completely red handed! 🚨\n\nCould you have escaped? Drop a comment below! 👇",
            "ig_body": f"{actor} Got Busted{in_game} 💀🚨\n\nCould you have escaped?! Drop your reaction below! 👇",
            "ig_extra_tags": ["police", "chase"],
        })
        candidates.append({
            "formula_target": "The Question",
            "screen_title": rf"{{\c&H00FFFF&}}COULD YOU SURVIVE THIS ESCAPE?{{\c&HFFFFFF&}} 🚨🚔",
            "screen_sub": rf"{{\c&H00E5FF&}}COPS SWARMED {actor_upper} RIGHT HERE{{\c&HFFFFFF&}}",
            "raw_hook": f"Can you survive 30 seconds against 50 cops{in_game} before getting busted?",
            "yt_title": f"50 Cops vs {actor}{in_game} 💀 #Shorts",
            "topic_tag": f"{tag_prefix}Police",
            "custom_desc": f"50 cops vs {actor}{in_game}! Look at this pursuit 🚨\n\nDrop a comment below! 👇",
            "ig_body": f"50 Cops vs {actor}{in_game} 💀🚨\n\nCould you survive 30s against this chase?! Drop your reaction below! 👇",
            "ig_extra_tags": ["police", "chase"],
        })
    elif has_stole_car:
        candidates.append({
            "formula_target": "The Superlative",
            "screen_title": rf"{{\c&H00FFFF&}}HE STOLE A RARE SUPERCAR{{\c&HFFFFFF&}} 🏎️💨",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} FIRST TIME DRIVING THIS{{\c&HFFFFFF&}}",
            "raw_hook": f"Why nobody told {actor} what happens when you steal this supercar{in_game}?",
            "yt_title": f"{actor} Stole a Supercar{in_game} 🏎️ #Shorts",
            "topic_tag": f"{tag_prefix}Supercars",
            "custom_desc": f"{actor} just stole a rare supercar{in_game} 🏎️💨\n\nWhat car would you drive? Drop a comment below! 👇",
            "ig_body": f"{actor} Stole a Supercar{in_game} 🏎️💨\n\nWhat car would you steal first? Drop your reaction below! 👇",
            "ig_extra_tags": ["supercars"],
        })
    elif has_combat:
        candidates.append({
            "formula_target": "The Stakes",
            "screen_title": rf"{{\c&H00FFFF&}}INTENSE {game_prefix}GUNFIGHT{{\c&HFFFFFF&}} 💥🔫",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} SURVIVED AGAINST ALL ODDS{{\c&HFFFFFF&}} 🤯",
            "raw_hook": f"How on earth did {actor} survive this insane shootout{in_game}?",
            "yt_title": f"Most Intense Shootout{in_game} 💀 #Shorts",
            "topic_tag": f"{tag_prefix}Combat",
            "custom_desc": f"Most intense shootout{in_game} with {actor}! Look at this clutch moment 💥🔫\n\nDrop a comment below! 👇",
            "ig_body": f"Most Intense Shootout{in_game} 💀💥\n\nHow did {actor} win this gunfight?! Drop your reaction below! 👇",
            "ig_extra_tags": ["clutch"],
        })
    elif has_crash:
        candidates.append({
            "formula_target": "The Clock",
            "screen_title": r"{\c&H00FFFF&}5 SECONDS BEFORE DISASTER{\c&HFFFFFF&} 💀💥",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} WAS NOT READY FOR THIS{{\c&HFFFFFF&}} 😭",
            "raw_hook": f"You only have 5 seconds before {actor} crashes and destroys everything?",
            "yt_title": f"5 Seconds Before Disaster{in_game} 😭 #Shorts",
            "topic_tag": f"{tag_prefix}Fails",
            "custom_desc": f"5 seconds before disaster strikes{in_game} 😭💥\n\nDrop a comment below! 👇",
            "ig_body": f"5 Seconds Before Disaster{in_game} 😭💥\n\nHe did NOT see that coming! Drop your reaction below! 👇",
            "ig_extra_tags": ["fail"],
        })
    elif has_npc_glitch:
        candidates.append({
            "formula_target": "The Reveal",
            "screen_title": rf"{{\c&H00FFFF&}}{game_prefix}NPCS ARE TOTALLY UNHINGED{{\c&HFFFFFF&}} 💀😭",
            "screen_sub": r"{\c&H00E5FF&}LOOK AT WHAT JUST HAPPENED HERE{\c&HFFFFFF&} 👀",
            "raw_hook": f"Look at what happens to this NPC the second you walk up to him{in_game}?",
            "yt_title": f"{game_prefix}NPCs Are Totally Broken 💀😭 #Shorts",
            "topic_tag": f"{tag_prefix}Fails",
            "custom_desc": f"{game_prefix}NPCs are totally broken and unhinged 💀😭\n\nDrop a comment below! 👇",
            "ig_body": f"{game_prefix}NPCs Are Totally Broken 💀😭\n\nDid you see what happened?! Drop your reaction below! 👇",
            "ig_extra_tags": ["glitch"],
        })
    elif has_physics:
        if is_gta or "gta 5 vs" in (low_text + " " + low_title):
            candidates.append({
                "formula_target": "The Question",
                "screen_title": r"{\c&H00FFFF&}GTA 5 VS GTA 6 DETAILS{\c&HFFFFFF&} 🤯",
                "screen_sub": r"{\c&H00E5FF&}CAN YOU SPOT THE DIFFERENCE?{\c&HFFFFFF&} 👀",
                "raw_hook": "Can you spot the difference between GTA 5 and GTA 6 physics?",
                "yt_title": "GTA 5 vs GTA 6 Details Comparison 🤯 #Shorts",
                "topic_tag": "GTA 6 Physics",
                "custom_desc": "Look at the physics comparison between GTA 5 and GTA 6 🤯\n\nCan you spot the difference? Drop a comment below! 👇",
                "ig_body": "GTA 5 vs GTA 6 Details Comparison 🤯👀\n\nCan you spot the difference?! Drop your reaction below! 👇",
                "ig_extra_tags": ["physics"],
            })
        candidates.append({
            "formula_target": "The Reveal",
            "screen_title": r"{\c&H00FFFF&}NEXT-GEN PHYSICS COMPARISON{\c&HFFFFFF&} 🔬🎮",
            "screen_sub": r"{\c&H00E5FF&}LOOK AT HOW REALISTIC THIS IS{\c&HFFFFFF&}",
            "raw_hook": f"Look at what happens to the physics{in_game} right here in this clip?",
            "yt_title": f"{game_prefix}Next-Gen Physics are Unreal 💀 #Shorts",
            "topic_tag": f"{tag_prefix}Physics",
            "custom_desc": f"{game_prefix}next-gen physics are completely unreal 🔬🎮\n\nDrop a comment below! 👇",
            "ig_body": f"{game_prefix}Next-Gen Physics are Unreal 💀\n\nDrop your reaction below! 👇",
            "ig_extra_tags": ["physics"],
        })
    elif has_first and (is_gta6 or "vice city" in (low_text + " " + low_title)):
        candidates.append({
            "formula_target": "The Direct Address",
            "screen_title": rf"{{\c&H00FFFF&}}FIRST DAY IN VICE CITY{{\c&HFFFFFF&}} 🌴🔥",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} FIRST TIME IN GTA 6{{\c&HFFFFFF&}}",
            "raw_hook": f"Do you realize what happened to {actor} on his first day in Vice City?",
            "yt_title": f"{actor} First Day in Vice City 💀 #Shorts",
            "topic_tag": "GTA 6 Vice City",
            "custom_desc": f"{actor} first day in Vice City hits totally different 🌴🔥\n\nDrop a comment below! 👇",
            "ig_body": f"{actor} First Day in Vice City 💀🌴\n\nDrop your reaction below! 👇",
            "ig_extra_tags": ["vicecity"],
        })
    elif has_first:
        candidates.append({
            "formula_target": "The Direct Address",
            "screen_title": r"{\c&H00FFFF&}FIRST TIME PLAYING THIS{\c&HFFFFFF&} 🔥🎮",
            "screen_sub": rf"{{\c&H00E5FF&}}{actor_upper} WAS NOT READY FOR THIS{{\c&HFFFFFF&}}",
            "raw_hook": f"Do you realize what happened to {actor} on his very first run?",
            "yt_title": f"{actor} First Time Trying This 💀 #Shorts",
            "topic_tag": f"{tag_prefix}Highlights",
            "custom_desc": f"{actor}'s reaction on his first run hits totally different 🔥\n\nDrop a comment below! 👇",
            "ig_body": f"{actor} First Time Trying This 💀🔥\n\nDrop your reaction below! 👇",
            "ig_extra_tags": ["highlights"],
        })
    else:
        short_name = clean_t[:25].upper() if clean_t else f"INSANE {game_prefix}MOMENT".strip()
        fallback_yt = f"{clean_t[:36]} 💀 #Shorts" if clean_t else f"Insane {game_prefix}Moment 💀 #Shorts"
        fallback_desc_head = clean_t if clean_t else f"Insane {game_prefix}moment".strip()
        candidates.append({
            "formula_target": "The Statistic",
            "screen_title": rf"{{\c&H00FFFF&}}{short_name}{{\c&HFFFFFF&}} 💀🔥",
            "screen_sub": r"{\c&H00E5FF&}WATCH TILL THE VERY END{\c&HFFFFFF&} 👀",
            "raw_hook": "99% of people will miss what happens in this clip right here?",
            "yt_title": fallback_yt,
            "topic_tag": f"{tag_prefix}Viral",
            "custom_desc": f"{fallback_desc_head} 💀🔥\n\nWhat would you have done in this situation? Drop a comment below! 👇",
            "ig_body": f"{fallback_desc_head} 💀\n\nDid you see what happened at the end? Drop your reaction below! 👇",
            "ig_extra_tags": ["highlights"],
        })

    return candidates


def engineer_viral_package(
    transcript_text: str,
    moment_sec: float = 0.0,
    stream_title: str = "",
    streamer: str = "",
    channel_niche: Optional[str] = None,
    brand_handle: Optional[str] = None,
) -> Dict:
    """
    Uses youtube-agent-skill algorithms to engineer a viral Shorts package:
    1. Generates candidate hooks tailored to video title, streamer, and spoken words
    2. Scores each with hookscore.py (Specificity, Address, Stakes, Curiosity, Brevity)
    3. Selects the #1 highest-scoring viral hook
    4. Lints companion YouTube title with title.py (mobile truncation, non-duplication)
    5. Crafts high-ranking YouTube description and Instagram Reels caption using config.json / env vars
    """
    cfg = bot_config.load_bot_config()
    resolved_niche = (channel_niche or cfg.get("channel_niche") or "Gaming & Highlights").strip()
    resolved_handle = bot_config.resolve_brand_handle(brand_handle)
    default_hashtags = cfg.get("default_hashtags") or list(bot_config.DEFAULT_HASHTAGS)
    cta_footer = bot_config.build_instagram_cta_footer(resolved_handle, cfg)

    is_gta6, is_gta, _ = _detect_game_context(transcript_text, stream_title, resolved_niche)
    candidates = generate_candidate_hooks(transcript_text, stream_title, streamer, resolved_niche)

    scored_candidates = []
    for c in candidates:
        raw_h = c["raw_hook"]
        if hookscore:
            parts, verdict, formula_name, hits = hookscore.score(raw_h)
            band = hookscore.band(verdict)
        else:
            parts, verdict, formula_name, hits = {}, 75, c["formula_target"], 1
            band = "STRONG"

        # Lint companion title
        yt_t = c["yt_title"]
        thumb_text = clean_text(c["screen_title"])
        if title_linter:
            title_report = title_linter.check(yt_t, thumb=thumb_text)
            title_score = title_report.get("score", 90)
        else:
            title_report = {}
            title_score = 90

        # Total packaging quality: 50% hook power + 50% title packaging
        overall_score = round(0.50 * verdict + 0.50 * title_score, 1)

        c["hook_score"] = verdict
        c["hook_band"] = band
        c["formula_name"] = formula_name
        c["properties"] = parts
        c["title_score"] = title_score
        c["overall_viral_score"] = overall_score
        scored_candidates.append(c)

    # Sort descending by overall viral score
    scored_candidates.sort(key=lambda x: x["overall_viral_score"], reverse=True)
    winner = scored_candidates[0]

    # Generate Algorithm-Optimized Description (100% channel retention, NO external stream links)
    clean_t = winner["yt_title"].replace(" #Shorts", "")
    t_tag = winner.get("topic_tag", "Highlights").replace(" ", "")

    yt_tag_list = list(default_hashtags)
    if "gaming" in resolved_niche.lower() or is_gta:
        yt_tag_list.append("Gaming")
    if is_gta6:
        yt_tag_list.extend(["GTA6", "GTA"])
    elif is_gta:
        yt_tag_list.append("GTA")
    if t_tag:
        yt_tag_list.append(t_tag)
    yt_tag_list.append("ViralShorts")
    yt_hashtag_line = bot_config.format_hashtag_list(yt_tag_list)

    niche_cta = (
        "🔴 Subscribe for daily insane gaming moments!"
        if ("gaming" in resolved_niche.lower() or is_gta)
        else f"🔴 Subscribe for daily {resolved_niche} highlights!"
    )

    if winner.get("custom_desc"):
        seo_description = f"{winner['custom_desc']}\n\n{niche_cta}\n\n{yt_hashtag_line}"
    else:
        desc_lines = [
            f"{clean_t} 💀🔥",
            "",
            "What would you have done in this situation? Drop a comment below! 👇",
            "",
            niche_cta,
            "",
            yt_hashtag_line,
        ]
        seo_description = "\n".join(desc_lines)

    ig_body = winner.get("ig_body") or (
        f"{clean_t} 💀\n\nDid you see what happened at the end? Drop your reaction below! 👇"
    )
    ig_tags = ["reels", *[t.lower() for t in default_hashtags], *(winner.get("ig_extra_tags") or [])]
    if "gaming" in resolved_niche.lower() or is_gta:
        ig_tags.append("gaming")
    if is_gta6:
        ig_tags.append("gta6")
    elif is_gta:
        ig_tags.append("gta")
    if t_tag:
        ig_tags.append(t_tag.lower())
    ig_hashtag_line = bot_config.format_hashtag_list(ig_tags, lowercase=True)

    ig_parts = [ig_body]
    if cta_footer:
        ig_parts.append(cta_footer)
    ig_parts.append(ig_hashtag_line)
    ig_caption = "\n\n".join(ig_parts)

    # High-ranking targeted tags (focused tags, avoiding spam wall)
    if is_gta6:
        targeted_tags = [
            "Shorts",
            "GTA 6",
            winner.get("topic_tag", "GTA 6 Gameplay"),
            "Grand Theft Auto VI",
            "Gaming Shorts",
            "Viral Shorts",
            "Funny Gaming Clips",
            "Trending Gaming",
        ]
    elif is_gta:
        targeted_tags = [
            "Shorts",
            "GTA",
            winner.get("topic_tag", "GTA Gameplay"),
            "Grand Theft Auto",
            "Gaming Shorts",
            "Viral Shorts",
            "Trending Gaming",
        ]
    else:
        targeted_tags = list(dict.fromkeys([
            *default_hashtags,
            winner.get("topic_tag", "Highlights"),
            resolved_niche,
            "Viral Shorts",
            "Stream Highlights",
        ]))

    if streamer and streamer.lower() not in ("unknown", "unknown streamer", ""):
        targeted_tags.append(streamer)

    return {
        "screen_title": winner["screen_title"],
        "screen_sub": winner["screen_sub"],
        "youtube_title": winner["yt_title"],
        "description": seo_description,
        "instagram_caption": ig_caption,
        "tags": targeted_tags,
        "viral_score": winner["overall_viral_score"],
        "hook_score": winner["hook_score"],
        "hook_band": winner["hook_band"],
        "hook_formula": winner["formula_name"],
        "title_score": winner["title_score"],
        "properties": winner.get("properties", {}),
        "candidates_evaluated": len(scored_candidates),
    }


if __name__ == "__main__":
    sample_transcript = "Oh my god! Speed just stole a police car and there are 5 cops chasing him! He crashed into the wall!"
    res = engineer_viral_package(sample_transcript, 300.0)
    print("\n=== VIRAL PACKAGE ENGINEERED ===")
    print(f"Hook Formula : {res['hook_formula']}")
    print(f"Viral Score  : {res['viral_score']}/100 ({res['hook_band']})")
    print(f"Hook Score   : {res['hook_score']}/100")
    print(f"Title Score  : {res['title_score']}/100")
    print(f"Screen Title : {res['screen_title']}")
    print(f"Screen Sub   : {res['screen_sub']}")
    print(f"YouTube Title: {res['youtube_title']}")
    print("\n--- Description ---")
    print(res["description"])
    print("\n--- Tags ---")
    print(", ".join(res["tags"]))
