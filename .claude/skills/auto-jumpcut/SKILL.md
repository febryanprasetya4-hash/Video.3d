---
name: auto-jumpcut
description: Automatic jump cuts for talking videos (vlogs, tutorials, podcasts, talking heads, screen recordings with voice) - removes silences, dead air and filler words (um, uh, eh, emm, anu) locally with whisper word timings or plain silence detection, in English, Indonesian or any language. Use for "remove silences", "jump cut", "tighten this", "hapus bagian diam", "buang eh/em", "potong jeda", "bikin lebih padat".
---

# Auto jump-cut (local, free)

```bash
JC=.claude/skills/auto-jumpcut/scripts/jumpcut.py
python3 $JC VIDEO -o VIDEO_cut.mp4 --transcribe --lang id    # transcribe + cut (en, id, auto, ...)
python3 $JC VIDEO -o VIDEO_cut.mp4                            # reuse <video>_clips/words.json
python3 $JC VIDEO -o VIDEO_cut.mp4 --mode audio               # no transcript, any language/music-free speech
python3 $JC VIDEO -o x.mp4 --dry-run                          # report only: what would be removed
```

## Modes
- **words** (default, best): keeps only spans where whisper heard words. Gaps longer than `--max-gap` are cut, and listed filler words are dropped. Whisper often doesn't write fillers out at all; then the filler sits in a gap and gets cut anyway. Needs `words.json` from `video-clipper transcribe` (`--transcribe` runs it, with `--lang`).
- **audio**: ffmpeg `silencedetect`, no transcript. Fast and language-free, but keeps fillers and loud breaths. Tune `--noise` (dB, default -35; use -30 for noisy rooms, -40 for quiet studio audio).

## Tuning
| Option | Default | Use |
|---|---|---|
| `--max-gap` | 0.45 s | pauses longer than this are removed. 0.25–0.35 = fast TikTok pace, 0.6–0.8 = natural/relaxed |
| `--pad` | 0.08 s | breathing room around speech; raise to 0.12 if word endings sound clipped |
| `--min-keep` | 0.25 s | drops tiny leftover fragments |
| `--keep-fillers` | off | keep um/uh/eh in words mode |
| `--audio-fade` | 12 ms | click-free fades at every join |

## Work loop
1. Run with `--dry-run` first on long videos; read `removed_percent` and `fillers_removed`. Around 15–35% removed is typical for talking heads; >50% usually means `--max-gap` is too tight or the transcript is poor (check `--lang`).
2. Render, then **listen at the joins**: transcribe the output again (`video-clipper transcribe OUT --lang ..`) and read `segments.txt`; it should read cleanly with no cut-off words. If words are clipped, raise `--pad`; if it feels breathless, raise `--max-gap`.
3. Outputs: `OUT`, `OUT.edl.json` (kept spans, for audit or re-use) and in words mode `OUT.words.json`, the transcript remapped to the new timeline. Feed it to captions without re-transcribing:
   `python3 .claude/skills/video-clipper/scripts/clipper.py cut OUT --start 0 --end <dur> -o final.mp4 --words OUT.words.json`

## Combine
- Clip first, then jump-cut each short (keeps the hook intact), or jump-cut the full video first and transcribe once, then clip from the tightened version.
- Jump cuts in a static talking head look abrupt; for long-form, alternate with a slight zoom (`--fit face --zoom 1.15` in video-clipper on every other span) or cover joins with B-roll (scene-and-beat).
- Music videos, vlogs with ambient sound: use audio mode carefully or skip; this is for speech.
