---
name: video-clipper
description: Free, local clipping of long videos in English, Indonesian or any whisper language (podcasts, interviews, streams, webinars, vlogs) into short captioned clips for TikTok, Reels and YouTube Shorts. Transcribes with local whisper, picks the strongest moments from the transcript, then cuts, reframes to 9:16 / 1:1 and burns word-by-word highlighted captions with ffmpeg. No account, no credits, no watermark, nothing uploaded. Use for "clip this video", "make shorts/reels from this", "bikin shorts/reels/tiktok dari video ini", "potong bagian terbaik", "highlight", "ngeclip".
---

# Video clipper (local, free)

Everything runs on this machine with `ffmpeg`, `python3` and the `hyperframes` CLI (for whisper transcription). The single tool is:

```bash
CLIP=.claude/skills/video-clipper/scripts/clipper.py   # path relative to the repo root
python3 $CLIP --help
```

## Work loop

### 1. Get the video
Use a file the user gave or put in the project. Run `python3 $CLIP probe VIDEO` to see duration, size and whether there is audio. Downloading from YouTube/TikTok is usually blocked by the network here and may break the platform's terms: ask the user to upload the file instead.

### 2. Transcribe
```bash
python3 $CLIP transcribe VIDEO --lang en      # English  -> model small.en (most accurate for English)
python3 $CLIP transcribe VIDEO --lang id      # Indonesian -> model small
python3 $CLIP transcribe VIDEO                # auto-detect (default) -> model small
```
- **Pass `--lang` whenever the language is known** (the user said so, the title/filename makes it obvious, or a first run showed it). Auto-detect can misfire on short, noisy or accented audio, e.g. tag Indonesian as Latin; the result then carries a `warning` and you must re-run with the right `--lang`. Any whisper code works (`ms`, `jv`, `ja`, `es`, ...).
- Mixed Indonesian–English speech: use `--lang id` (whisper keeps English words inside Indonesian sentences fairly well); use `--lang en` only if English dominates.
- Models: default `small.en` for English, `small` otherwise (~0.4x realtime on CPU). `--model medium` / `medium.en` for hard audio, `base` / `base.en` for speed. `.en` models are English-only and are refused for other languages.
- Output goes to `<video>_clips/`: `segments.txt` (timestamped lines, the thing to read), `segments.json`, `words.json` (word timings used for captions). The JSON result reports `language` and `model`.
- First run downloads the whisper model from huggingface.co. If it fails with a network/proxy error, the environment must allow `huggingface.co` and its CDN (`us.aws.cdn.hf.co`); the script already sets `NODE_USE_ENV_PROXY=1`.

### 3. Pick moments (your judgement — this is the core of the job)
Read `segments.txt` in full. Choose clips that:
- **Hook in the first 1–3 s**: a bold claim, a question, a number, conflict, a surprising line. Start *on* that line, not on filler (EN: "so", "um", "you know", "anyway"; ID: "jadi", "eh", "oke", "nah"; greetings and intros).
- **Stand alone**: one idea, understandable without the rest of the video; no dangling references ("like I said earlier", "seperti tadi saya bilang").
- **End on a payoff**: punchline, conclusion, or a strong line. Never cut mid-sentence; end at a line end plus ~0.2–0.4 s.
- **Length**: 20–60 s for Shorts/Reels/TikTok (15–90 s is the hard range) unless the user says otherwise.
- Don't overlap clips; prefer variety of topics.

Write titles, hooks and the plan table in the language the user is chatting in; captions always follow the spoken language. Default 3–5 clips (more for long videos, ~1 per 5–8 min). Write the plan and show it to the user as a table (no, title, start–end, length, hook line, why it works, score 1–10) before rendering, unless they asked you to just go ahead.

Plan file (`clips.json`):
```json
{"clips": [
  {"title": "Hook 3 detik pertama", "start": "0:09.0", "end": "0:19.4", "hook": "Rahasia 3 detik pertama"},
  {"title": "Satu klip satu ide",   "start": 19.5,     "end": 28.3}
]}
```
`hook` (optional) is a short title box at the top; keep it ≤ 6 words, written in the video's language (English video → English hook, Indonesian → Indonesian) unless the user asks otherwise. Snap `start`/`end` to word times from `segments.txt`, starting ~0.1 s before the first word.

### 4. Render
```bash
python3 $CLIP batch VIDEO --plan clips.json                 # -> <video>_clips/clips/01-title.mp4 ...
python3 $CLIP cut VIDEO --start 1:23.4 --end 2:05 -o out.mp4  # single clip
```
Render options (both commands):
| Option | Default | Notes |
|---|---|---|
| `--format` | `vertical` | `vertical` 1080x1920, `square`, `landscape`, `original` |
| `--fit` | `crop` | `crop` fixed crop; **`face` crop follows the speaker's face** (face-reframe skill, best default for talking heads); `blur` keeps the whole frame over a blurred copy (screen recordings, slides, wide group shots) |
| `--zoom` | `1.0` | with `--fit face`: >1 crops tighter on the face |
| `--x` / `--y` | `0.5` | crop focus, 0=left/top … 1=right/bottom. Look at a frame first to centre the speaker |
| `--no-captions` | captions on | captions need `words.json` from step 2 |
| `--words-per-caption` | `3` | 1–2 = punchier, 4–5 = calmer |
| `--highlight` | `FFD400` | active-word colour |
| `--caption-scale`, `--caption-y` | `1.0`, auto | size; bottom margin as fraction of height (vertical default 0.30 keeps clear of app UI) |
| `--no-uppercase`, `--no-pop` | | caption casing and the pop animation |
| `--hook TEXT`, `--hook-seconds N` | | top title; 0 = whole clip |
| `--fade 0.3` | 0 | fade in/out (video + audio) |
| `--no-loudnorm` | loudnorm on | audio normalised to -14 LUFS for social |

### 5. Check before handing over
- The JSON result lists each clip's duration and size; confirm they match the plan.
- Grab frames and look at them (crop framing, caption position, nothing cut off):
  `ffmpeg -loglevel error -ss 2 -i CLIP.mp4 -frames:v 1 -vf scale=540:-1 frame.png`
- If the speaker is off-centre, use `--fit face` (or `--x` for a fixed offset); if faces still get cut, use `--fit blur`.
- Whisper mishears names and slang: fix words in `words.json` (text only, keep times) and re-render to correct captions.

### 6. Deliver
Send the clips with SendUserFile, list title / length / hook for each. Large outputs belong outside git (add `*_clips/` to `.gitignore` if the work dir is inside the repo).

## Going further
- **Tighter pacing**: run the auto-jumpcut skill on each rendered clip (or on the source first) to drop pauses and um/uh/eh; it outputs remapped `words.json` for captions.
- **B-roll and music cuts**: scene-and-beat finds shots and beats and renders beat-synced montages.
- **Fancier animated captions or branded intros/outros**: use the Remotion or HyperFrames skills with `words.json` as the timing source, and render the cut clip as the background video.
- **Silence/filler removal** inside a clip: `.claude/skills/media-use/scripts/transcript-cut.mjs` (HyperFrames) or ffmpeg `silenceremove`.

## Fonts
Captions use the bundled Inter Black / ExtraBold (`assets/fonts`, SIL OFL 1.1, see `LICENSE-Inter.txt`), so they look the same on any machine.
