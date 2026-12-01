# Engine Models

This directory stores lightweight local inference models used by StreamClipBot's video and audio pipeline.

## Included Model

- **`face_detection_yunet_2023mar.onnx`** (~227 KB)
  OpenCV Zoo YuNet face detector bundled directly in the repository for fast, zero-setup streamer facecam detection (`engine/scripts/layout_engine.py` and `engine/scripts/clip.py`).

## Auto-Downloaded / Optional Models

To keep the repository well under **GitHub's 100 MB per-file limit**, large speech and object-detection weights are **not** committed to Git:

1. **Faster-Whisper `base` (~145 MB)**
   - Automatically downloaded and cached from HuggingFace on the first transcription run (`WhisperModel("base", device="cpu", compute_type="int8")`).
   - For offline or pre-baked cloud/Kaggle datasets, you may optionally place a local CTranslate2 Faster-Whisper model directory at `engine/models/whisper-base/`. When present, `cli_worker.py`, `clip.py`, and `clips_kitty_engine.py` load it automatically without internet access.

2. **YOLOX-S Person Detector (`person_yolox_s_2022nov.onnx`, ~35 MB, optional)**
   - Referenced by `engine/scripts/player_track.py` (OpenCV Zoo, Apache-2.0) for dynamic third-person player panning.
   - If not present locally, `player_track.py` cleanly returns `None` and the renderer falls back to centered / facecam-aware 9:16 framing.
