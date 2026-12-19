#!/usr/bin/env python3
"""Scene detection, beat detection and beat-synced montages.

  scenes   VIDEO [--threshold 27] [--min-len 0.8] [--sheet] [--split DIR]
           -> VIDEO_scenes.json (+ contact sheet PNG to look at, + one file per scene)
  beats    AUDIO [--start 0] [--duration 30]
           -> AUDIO_beats.json: tempo, beat times, bar (downbeat) times
  montage  --plan montage.json -o OUT.mp4
           cut shots on the music's beats / bars and render with the track

montage.json
{
  "music": "song.mp3", "music_start": 12.0, "duration": 20,
  "cut": "bar",                      # beat | 2beats | bar | 2bars | <number of beats>
  "format": "vertical",              # vertical | square | landscape
  "fit": "crop",                     # crop | blur
  "original_audio": 0.0,             # 0..1 volume of the shots' own sound under the music
  "fade_out": 1.0,
  "shots": [
    {"video": "broll1.mp4", "start": 3.2},
    {"video": "broll2.mp4", "start": 10.0, "slots": 2}   # hold this shot for 2 cut slots
  ]
}
Shots are used in order (and cycled if the music is longer than the list).
Paths in the plan are relative to the plan file.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

FORMATS = {"vertical": (1080, 1920), "square": (1080, 1080), "landscape": (1920, 1080)}


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def ffprobe_duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        die(f"cannot read {p}")


# ------------------------------------------------------------------ scenes
def cmd_scenes(a):
    try:
        from scenedetect import detect, ContentDetector, AdaptiveDetector
    except ImportError:
        die("needs PySceneDetect: pip install scenedetect opencv-python-headless")
    video = Path(a.video).resolve()
    det = (AdaptiveDetector(min_scene_len=1) if a.adaptive
           else ContentDetector(threshold=a.threshold, min_scene_len=1))
    print("detecting scenes ...", file=sys.stderr)
    raw = detect(str(video), det, start_time=a.start, end_time=a.end, show_progress=False)
    scenes = []
    for s, e in raw:
        ss, ee = s.seconds, e.seconds
        if scenes and ee - ss < a.min_len:  # glue tiny flashes onto the previous scene
            scenes[-1]["end"] = round(ee, 3)
            continue
        scenes.append({"start": round(ss, 3), "end": round(ee, 3)})
    if not scenes:
        scenes = [{"start": 0.0, "end": round(ffprobe_duration(video), 3)}]
    for i, sc in enumerate(scenes, 1):
        sc["index"] = i
        sc["duration"] = round(sc["end"] - sc["start"], 3)
    out = Path(a.out) if a.out else video.with_name(video.stem + "_scenes.json")
    out.write_text(json.dumps({"video": str(video), "scenes": scenes}, indent=1))
    res = {"scenes": len(scenes), "json": str(out)}

    if a.sheet:
        sheet = out.with_suffix(".png")
        tmp = out.parent / (out.stem + "_thumbs")
        tmp.mkdir(exist_ok=True)
        for sc in scenes:
            t = sc["start"] + sc["duration"] / 2
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                            "-frames:v", "1", "-vf",
                            f"scale=320:-2,drawtext=text='{sc['index']}  {sc['start']:.1f}s':"
                            "x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6",
                            str(tmp / f"{sc['index']:04d}.png")])
        cols = min(6, len(scenes))
        rows = -(-len(scenes) // cols)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "1", "-i", str(tmp / "%04d.png"),
                        "-vf", f"tile={cols}x{rows}:padding=4:color=black", "-frames:v", "1", str(sheet)])
        for f in tmp.glob("*.png"):
            f.unlink()
        tmp.rmdir()
        res["sheet"] = str(sheet)

    if a.split:
        d = Path(a.split)
        d.mkdir(parents=True, exist_ok=True)
        for sc in scenes:
            o = d / f"{video.stem}-scene{sc['index']:03d}.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{sc['start']:.3f}", "-i", str(video),
                            "-t", f"{sc['duration']:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                            "-c:a", "aac", "-movflags", "+faststart", str(o)])
        res["split_dir"] = str(d.resolve())
    print(json.dumps(res, indent=1))


# ------------------------------------------------------------------- beats
def analyse_beats(audio, start=0.0, duration=None):
    try:
        import librosa
        import numpy as np
    except ImportError:
        die("needs librosa: pip install librosa")
    y, sr = librosa.load(str(audio), sr=22050, mono=True, offset=start, duration=duration)
    if len(y) < sr:
        die("audio too short")
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr, units="frames")
    tempo = float(np.atleast_1d(tempo)[0])
    beats = librosa.frames_to_time(frames, sr=sr)
    # bar phase: which of the 4 beat positions carries the most onset energy
    strength = onset[np.clip(frames, 0, len(onset) - 1)] if len(frames) else np.array([])
    phase = int(np.argmax([strength[p::4].sum() for p in range(4)])) if len(beats) >= 8 else 0
    bars = beats[phase::4]
    return {"tempo": round(tempo, 2), "start": start,
            "beats": [round(float(b), 3) for b in beats],
            "bars": [round(float(b), 3) for b in bars],
            "duration": round(len(y) / sr, 3)}


def cmd_beats(a):
    audio = Path(a.audio).resolve()
    res = analyse_beats(audio, a.start, a.duration)
    out = Path(a.out) if a.out else audio.with_name(audio.stem + "_beats.json")
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps({"tempo": res["tempo"], "beats": len(res["beats"]), "bars": len(res["bars"]),
                      "first_beats": res["beats"][:8], "json": str(out)}, indent=1))


# ----------------------------------------------------------------- montage
def cut_points(info, cut):
    beats, bars = info["beats"], info["bars"]
    if cut == "beat":
        return beats
    if cut == "2beats":
        return beats[::2]
    if cut == "bar":
        return bars
    if cut == "2bars":
        return bars[::2]
    try:
        n = int(cut)
    except ValueError:
        die(f"bad cut {cut!r}")
    return beats[::max(1, n)]


def cmd_montage(a):
    plan_path = Path(a.plan).resolve()
    plan = json.loads(plan_path.read_text())
    base = plan_path.parent
    music = (base / plan["music"]).resolve()
    m_start = float(plan.get("music_start", 0))
    dur = float(plan.get("duration") or (ffprobe_duration(music) - m_start))
    info = analyse_beats(music, m_start, dur)
    cuts = [t for t in cut_points(info, str(plan.get("cut", "bar"))) if 0.15 < t < dur - 0.15]
    bounds = [0.0] + cuts + [dur]
    slots = [(s, e) for s, e in zip(bounds, bounds[1:]) if e - s > 0.05]
    shots = plan["shots"]
    if not shots:
        die("plan has no shots")

    # assign shots to slots; lengths in whole frames from snapped cumulative boundaries,
    # so rounding never accumulates and every cut lands on its beat
    FPS = 30
    seq, si, k = [], 0, 0
    while k < len(slots):
        shot = shots[si % len(shots)]
        n = int(shot.get("slots", 1))
        s0, e0 = slots[k][0], slots[min(k + n, len(slots)) - 1][1]
        seq.append((shot, round(e0 * FPS) - round(s0 * FPS)))
        k += n
        si += 1

    W, H = FORMATS[plan.get("format", "vertical")]
    fit = plan.get("fit", "crop")
    orig_vol = float(plan.get("original_audio", 0))
    inputs, idx = [], {}
    for shot, _ in seq:
        p = str((base / shot["video"]).resolve())
        if p not in idx:
            idx[p] = len(inputs)
            inputs.append(p)
    mi = len(inputs)
    parts, vlab, alab = [], [], []
    for i, (shot, nf) in enumerate(seq):
        n = idx[str((base / shot["video"]).resolve())]
        s = float(shot.get("start", 0))
        L = nf / FPS
        f0 = round(s * FPS)
        vtrim = f"fps={FPS},trim=start_frame={f0}:end_frame={f0 + nf},setpts=PTS-STARTPTS"
        if fit == "blur":
            parts.append(f"[{n}:v]{vtrim},split=2[b{i}][f{i}];"
                         f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:2[bb{i}];"
                         f"[f{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[ff{i}];"
                         f"[bb{i}][ff{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v{i}]")
        else:
            parts.append(f"[{n}:v]{vtrim},"
                         f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                         f"setsar=1,format=yuv420p[v{i}]")
        vlab.append(f"[v{i}]")
        if orig_vol > 0:
            parts.append(f"[{n}:a]atrim=start={s:.3f}:duration={L:.3f},asetpts=PTS-STARTPTS,"
                         f"aformat=sample_rates=48000:channel_layouts=stereo[oa{i}]")
            alab.append(f"[oa{i}]")
    parts.append("".join(vlab) + f"concat=n={len(seq)}:v=1:a=0[v]")
    fo = float(plan.get("fade_out", 1.0))
    music_chain = (f"[{mi}:a]atrim=start={m_start:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,"
                   f"aformat=sample_rates=48000:channel_layouts=stereo")
    if fo > 0:
        music_chain += f",afade=t=out:st={max(dur - fo, 0):.3f}:d={fo:.3f}"
    if orig_vol > 0:
        parts.append(music_chain + "[mus]")
        parts.append("".join(alab) + f"concat=n={len(seq)}:v=0:a=1,volume={orig_vol}[orig]")
        parts.append("[mus][orig]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        parts.append(music_chain + "[a]")
    script = Path(a.output + ".filter.txt")
    script.write_text(";\n".join(parts))
    cmd = ["ffmpeg", "-loglevel", "error", "-stats", "-y"]
    for p in inputs:
        cmd += ["-i", p]
    cmd += ["-i", str(music), "-filter_complex_script", str(script), "-map", "[v]", "-map", "[a]",
            "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", a.output]
    r = subprocess.run(cmd)
    script.unlink(missing_ok=True)
    if r.returncode:
        die("ffmpeg failed")
    print(json.dumps({"file": str(Path(a.output).resolve()), "tempo": info["tempo"], "cut": plan.get("cut", "bar"),
                      "shots": len(seq), "cut_times": [round(t, 2) for t in cuts],
                      "duration": round(ffprobe_duration(a.output), 2)}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scenes")
    p.add_argument("video")
    p.add_argument("--threshold", type=float, default=27.0, help="lower = more cuts (ContentDetector)")
    p.add_argument("--adaptive", action="store_true", help="AdaptiveDetector: better with fast camera motion")
    p.add_argument("--min-len", type=float, default=0.8, help="merge scenes shorter than this (s)")
    p.add_argument("--start"), p.add_argument("--end")
    p.add_argument("--sheet", action="store_true", help="also write a contact sheet PNG")
    p.add_argument("--split", metavar="DIR", help="export each scene as its own MP4")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_scenes)
    p = sub.add_parser("beats")
    p.add_argument("audio")
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--duration", type=float)
    p.add_argument("--out")
    p.set_defaults(fn=cmd_beats)
    p = sub.add_parser("montage")
    p.add_argument("--plan", required=True)
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(fn=cmd_montage)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
