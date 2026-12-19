---
name: face-reframe
description: Face-tracking auto-reframe - turns landscape (16:9) footage into vertical 9:16, square or any aspect where the crop follows the speaker's face smoothly, holds still while they stay put, and snaps on scene cuts. Local OpenCV YuNet, no account. Use for "reframe to vertical", "follow the face", "auto crop to 9:16 for TikTok/Reels/Shorts", "crop ngikutin wajah", "jadiin portrait".
---

# Face reframe (local, free)

```bash
RF=.claude/skills/face-reframe/scripts/reframe.py
python3 $RF VIDEO -o OUT.mp4                         # whole video -> 1080x1920 following the face
python3 $RF VIDEO -o OUT.mp4 --start 1:20 --end 2:05 # one section
python3 $RF VIDEO -o OUT.mp4 --aspect 1:1 --size 1080x1080
python3 $RF VIDEO -o DEBUG.mp4 --debug               # full frame with the moving crop box: check this first
```
Inside clip workflows use **video-clipper `--fit face`** (same engine, captions included):
`python3 .claude/skills/video-clipper/scripts/clipper.py batch VIDEO --plan clips.json --fit face`

## How it behaves
- Samples ~6 frames/s, detects faces (YuNet, `assets/face_detection_yunet_2023mar.onnx`), follows the largest confident face and sticks to the same person.
- **Dead zone** (`--deadzone 0.07` of frame width): the camera stays still while the face moves a little, like a human operator; then it eases over. Lower = tighter tracking, higher = calmer.
- **Smoothing** (`--smooth 0.5` s) removes jitter; scene cuts reset the camera instantly instead of panning across the cut.
- No face in a scene: holds the last position, otherwise centres.
- `--zoom 1.2` crops tighter around the face (punch-in); the source must have resolution to spare (4K/1440p source for zoom on 1080 output).
- Output keeps the original audio untouched. Writes `OUT.path.json` (crop path, face coverage, scene cuts).

## Check
- Result prints `face_coverage`: below ~0.6 means the face is often missed (profile view, small/far face, dark footage). Look at a `--debug` render; for wide shots or two people talking use `--fit blur` in video-clipper instead, or reframe each speaker's section separately.
- Grab frames from the output (`ffmpeg -ss T -i OUT.mp4 -frames:v 1 f.png`) at fast-moving moments and confirm the head is not cut.

## Limits
- Follows the most prominent face, not necessarily the one talking (no active-speaker detection). For two-person podcasts, cut per speaker turn and reframe each section, or use split-screen.
- Needs `opencv-python-headless` and `numpy` (`pip install -r .claude/skills/face-reframe/requirements.txt`).
- Model file: if missing, download from huggingface.co/opencv/face_detection_yunet (MIT licence).
