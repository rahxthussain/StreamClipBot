"""Layout Engine for StreamClipBot — 100% Pro Aspect Ratio & Zero Distortion.

Guarantees:
1. NEVER stretches or distorts pixel aspect ratios (SAR=1/1, DAR=9/16).
2. Dynamic Streamer Facecam detection: if no streamer is present (e.g. trailer, raw gameplay),
   automatically applies the Cinematic Blurred Canvas instead of breaking into an ugly duplicate slice.
3. Pro Framing modes:
   - 'auto': Automatically picks Split-Stack if streamer facecam exists; otherwise Cinematic Blur.
   - 'blur_canvas': 16:9 native gameplay centered over high-aesthetic blurred canvas (0% distortion).
   - 'fill_9x16': Mathematical 9:16 vertical crop (0% distortion, full screen fill).
   - 'split_stack': Streamer top (3:2 crop -> 3:2 target) + Gameplay bottom (9:10 crop -> 9:10 target).
   - 'corner_pip': Full 9:16 gameplay with 1:1 streamer box in top corner (0% distortion).
"""

import os
import sys
import cv2
import numpy as np
from typing import Dict, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
BOT_ROOT = os.path.abspath(os.path.join(HERE, ".."))
MODELS_DIR = os.path.join(BOT_ROOT, "models")
YUNET_MODEL = os.path.join(MODELS_DIR, "face_detection_yunet_2023mar.onnx")


def detect_streamer_facecam(video_path: str, max_check_frames: int = 40) -> Optional[Dict]:
    """Detects whether a persistent streamer facecam exists, and returns its bounding coordinates."""
    if not os.path.isfile(YUNET_MODEL) or not os.path.isfile(video_path):
        return None

    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if total_frames <= 0 or w <= 0 or h <= 0:
        cap.release()
        return None

    detector = cv2.FaceDetectorYN.create(YUNET_MODEL, "", (w, h), score_threshold=0.6)
    detector.setInputSize((w, h))

    step = max(1, total_frames // max_check_frames)
    detections = []

    for f_idx in range(0, total_frames, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
        ret, frame = cap.read()
        if not ret:
            break
        _, faces = detector.detect(frame)
        if faces is not None and len(faces) > 0:
            for face in faces:
                x, y, fw, fh = [float(v) for v in face[:4]]
                if (x < w * 0.45 or x > w * 0.55) and (40 < fw < 400):
                    detections.append((x, y, fw, fh, f_idx))

    cap.release()

    if len(detections) >= max(3, int(max_check_frames * 0.15)):
        xs = [d[0] + d[2] / 2 for d in detections]
        ys = [d[1] + d[3] / 2 for d in detections]
        fws = [d[2] for d in detections]
        fhs = [d[3] for d in detections]

        avg_cx = float(np.median(xs))
        avg_cy = float(np.median(ys))
        avg_fw = float(np.median(fws))
        avg_fh = float(np.median(fhs))

        if np.std(xs) < 60 and np.std(ys) < 60:
            return {
                "center_x": avg_cx,
                "center_y": avg_cy,
                "face_w": avg_fw,
                "face_h": avg_fh,
                "is_left": (avg_cx < w / 2),
                "is_top": (avg_cy < h / 2),
                "source_w": w,
                "source_h": h,
            }

    return None


def build_filter_complex(
    template_mode: str,
    video_path: str,
    escaped_ass_path: Optional[str] = None,
) -> Tuple[str, str]:
    """Builds a mathematically exact FFmpeg filter graph with ZERO aspect ratio distortion.

    Returns:
        (filter_complex_string, actual_applied_mode)
    """
    facecam = detect_streamer_facecam(video_path)
    has_streamer = facecam is not None

    chosen_mode = template_mode.lower()
    if "auto" in chosen_mode or "split" in chosen_mode:
        if not has_streamer and ("auto" in chosen_mode or "split" in chosen_mode):
            applied_mode = "blur_canvas"
        else:
            applied_mode = "split_stack"
    elif "corner" in chosen_mode:
        if not has_streamer:
            applied_mode = "blur_canvas"
        else:
            applied_mode = "corner_pip"
    elif "fill" in chosen_mode or "smart" in chosen_mode:
        applied_mode = "fill_9x16"
    else:
        applied_mode = "blur_canvas"

    has_ass = bool(escaped_ass_path)

    # 1. CINEMATIC BLUR CANVAS (100% UNSTRETCHED NATIVE 16:9 GAMEPLAY)
    if applied_mode == "blur_canvas":
        if has_ass:
            filter_str = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.14:contrast=1.05[bg]; "
                "[0:v]scale=1080:608:flags=lanczos,drawbox=x=0:y=0:w=iw:h=ih:color=white@0.4:t=3[main]; "
                f"[bg][main]overlay=x=0:y=656[comp]; "
                f"[comp]ass='{escaped_ass_path}'[outv]"
            )
        else:
            filter_str = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.14:contrast=1.05[bg]; "
                "[0:v]scale=1080:608:flags=lanczos,drawbox=x=0:y=0:w=iw:h=ih:color=white@0.4:t=3[main]; "
                "[bg][main]overlay=x=0:y=656[outv]"
            )

    # 2. PRO FULLSCREEN 9:16 CROP (100% UNSTRETCHED VERTICAL FILL)
    elif applied_mode == "fill_9x16":
        if has_ass:
            filter_str = (
                "[0:v]crop=608:1080:(in_w-608)/2:0,scale=1080:1920:flags=lanczos[comp]; "
                f"[comp]ass='{escaped_ass_path}'[outv]"
            )
        else:
            filter_str = (
                "[0:v]crop=608:1080:(in_w-608)/2:0,scale=1080:1920:flags=lanczos[outv]"
            )

    # 3. PRO STREAMER SPLIT STACK (STREAMER TOP + GAMEPLAY BOTTOM)
    elif applied_mode == "split_stack":
        cx = int(facecam["center_x"]) if facecam else 188
        cy = int(facecam["center_y"]) if facecam else 550
        
        crop_h = 420
        crop_w = int(crop_h * 1.5)  # 630px (exact 3:2 aspect ratio)
        crop_x = max(0, min(1920 - crop_w, cx - crop_w // 2))
        crop_y = max(0, min(1080 - crop_h, cy - crop_h // 2))

        game_w = 972  # exact 9:10 aspect ratio
        game_h = 1080
        game_x = (1920 - game_w) if (facecam and facecam["is_left"]) else 0

        if has_ass:
            filter_str = (
                f"[0:v]crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale=1080:720:flags=lanczos[cam]; "
                f"[0:v]crop={game_w}:{game_h}:{game_x}:0,scale=1080:1200:flags=lanczos[game]; "
                "[cam][game]vstack=inputs=2[stacked]; "
                f"[stacked]ass='{escaped_ass_path}'[outv]"
            )
        else:
            filter_str = (
                f"[0:v]crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale=1080:720:flags=lanczos[cam]; "
                f"[0:v]crop={game_w}:{game_h}:{game_x}:0,scale=1080:1200:flags=lanczos[game]; "
                "[cam][game]vstack=inputs=2[outv]"
            )

    # 4. PRO CORNER PIP (FULL 9:16 GAME + 1:1 STREAMER BOX)
    elif applied_mode == "corner_pip":
        cx = int(facecam["center_x"]) if facecam else 188
        cy = int(facecam["center_y"]) if facecam else 550
        box_dim = 400
        box_x = max(0, min(1920 - box_dim, cx - box_dim // 2))
        box_y = max(0, min(1080 - box_dim, cy - box_dim // 2))

        pip_x = 680 if (not facecam or facecam["is_left"]) else 40

        if has_ass:
            filter_str = (
                "[0:v]crop=608:1080:(in_w-608)/2:0,scale=1080:1920:flags=lanczos[bg]; "
                f"[0:v]crop={box_dim}:{box_dim}:{box_x}:{box_y},scale=360:360:flags=lanczos,"
                "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.9:t=4[pip]; "
                f"[bg][pip]overlay=x={pip_x}:y=180[comp]; "
                f"[comp]ass='{escaped_ass_path}'[outv]"
            )
        else:
            filter_str = (
                "[0:v]crop=608:1080:(in_w-608)/2:0,scale=1080:1920:flags=lanczos[bg]; "
                f"[0:v]crop={box_dim}:{box_dim}:{box_x}:{box_y},scale=360:360:flags=lanczos,"
                "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.9:t=4[pip]; "
                f"[bg][pip]overlay=x={pip_x}:y=180[outv]"
            )

    return filter_str, applied_mode
