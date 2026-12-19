---
name: scene-and-beat
description: Scene-cut detection and music beat/bar detection, plus beat-synced montages - find every shot change in footage (contact sheet, split into files), get a song's tempo, beats and bars, and auto-cut B-roll or highlights exactly on the beat. Local (PySceneDetect, librosa, ffmpeg). Use for "detect scenes", "split by shot", "sync cuts to the music", "beat sync edit", "montage", "potong sesuai beat", "deteksi pergantian scene", "bikin video musik / highlight reel".
---

# Scenes and beats (local, free)

```bash
SB=.claude/skills/scene-and-beat/scripts/scenebeat.py
python3 $SB scenes VIDEO --sheet                 # VIDEO_scenes.json + VIDEO_scenes.png contact sheet
python3 $SB scenes VIDEO --split shots/          # also export every scene as its own mp4
python3 $SB beats SONG.mp3 --start 30 --duration 20   # tempo, beats[], bars[] (times relative to --start)
python3 $SB montage --plan montage.json -o reel.mp4   # cut shots on beats/bars, music underneath
```

## Scenes
- `ContentDetector` with `--threshold 27`: lower (20) finds softer cuts, higher (35) ignores flashes. `--adaptive` handles fast camera motion better. `--min-len` merges very short flashes.
- **Look at the contact sheet** (`--sheet`): one numbered frame per scene. Use it to pick B-roll or the best shots, then reference scenes by `start` from the JSON.
- Uses: split a long recording into shots, find B-roll, align edits to existing cuts, count cuts/pacing in a reference video.

## Beats
- librosa beat tracking. Tempo is usually right; it can come out at half or double (e.g. 60 vs 120). If so, cut on `2beats`/`beat` accordingly.
- `bars` = every 4th beat, phase chosen by the strongest accents. Treat it as an estimate for 4/4 music; check that cuts feel on the "one".

## Montage plan
```json
{
  "music": "song.mp3", "music_start": 32.0, "duration": 15,
  "cut": "bar",
  "format": "vertical", "fit": "crop",
  "original_audio": 0.0, "fade_out": 1.0,
  "shots": [
    {"video": "shots/a.mp4", "start": 1.5},
    {"video": "shots/b.mp4", "start": 0.0, "slots": 2},
    {"video": "clip.mp4", "start": 84.2}
  ]
}
```
- `cut`: `beat` (fast, energetic), `2beats`, `bar` (default, calm), `2bars`, or a number of beats. Mix pace by giving key shots `"slots": 2`.
- Shots run in order and repeat if the music is longer. Paths are relative to the plan file. `start` = where in each source to begin; pick moments with motion from the contact sheet.
- Cuts are frame-snapped to the beat grid (30 fps), so they do not drift.
- `original_audio` 0.2–0.4 keeps ambience under the music; `fit: blur` for footage that must not be cropped.
- Pick `music_start` on a strong section (drop/chorus): run `beats` on the whole song and look for where onsets get dense, or ask the user.

## Work loop for a highlight reel / music edit
1. `scenes --sheet --split` on each source; look at the sheets and choose shots.
2. `beats` on the song; choose the section and `cut` density.
3. Write `montage.json`, render, then grab a frame per shot to check framing.
4. Add titles/captions/grade afterwards with video-clipper (hook), Remotion/HyperFrames (animated text) or media-use (LUT looks).

Music must be something the user has rights to; for royalty-free music use media-use (HeyGen library) or the ElevenLabs connector.
Requires `pip install -r .claude/skills/scene-and-beat/requirements.txt`.
