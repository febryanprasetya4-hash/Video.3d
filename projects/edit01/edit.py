#!/usr/bin/env python3
"""Edit 01: talking-head short, 'copy gue 100%'.

Visuals (camera moves, animated captions, keyword callouts, counters, B-roll whip) are made
in Remotion: remotion/src. Audio (voice cleanup, ducked music, SFX) is mixed here with ffmpeg.

Steps (run from this folder):
  python3 edit.py prep     # HD intermediates + captions.json into remotion/public
  python3 edit.py render   # Remotion render -> work/visual.mp4
  python3 edit.py mix      # audio mix + mux -> final.mp4
  python3 edit.py all
Uses: stock-footage (B-roll from Pixabay), assets/sfx, assets/musik, words from video-clipper transcribe.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SRC = HERE / "source.mp4"
WORDS = HERE / "work/words.json"
BROLL = HERE / "broll/uang-dihitung.mp4"
MUSIC = ROOT / "assets/musik/hiphop-energik.mp3"
SFX = ROOT / "assets/sfx"
FONTS = ROOT / ".claude/skills/video-clipper/assets/fonts"
RM = HERE / "remotion"
PUB = RM / "public"
VISUAL = HERE / "work/visual.mp4"
DUR = 36.1

# (file, start time, volume) - timed to the Remotion animations in remotion/src/timeline.ts
SFX_CUES = [
    ("transisi/whoosh-cepat-01.mp3", 0.00, 0.35),      # intro pull-back
    ("ketegangan/riser-pendek.mp3", 9.60, 0.18),       # builds into "two things"
    ("teks/teks-pop.mp3", 10.02, 0.40),                # "2 THINGS YOU CAN'T COPY" badge
    ("impact/cinematic-hit.mp3", 12.58, 0.40),         # #1 CONSISTENCY
    ("impact/kick-drum.mp3", 14.04, 0.55),             # #2 AUTHORITY
    ("ui/pop-renyah.mp3", 22.88, 0.35),                # views counter
    ("transisi/whoosh-tipis.mp3", 23.85, 0.35),        # whip into B-roll
    ("ui/kasir-cha-ching.mp3", 24.60, 0.30),           # $ counter lands
    ("transisi/whoosh-tipis.mp3", 25.55, 0.25),        # back to speaker
    ("teks/whoosh-teks-masuk.mp3", 31.00, 0.30),       # AUTHORITY (2nd)
    ("teks/ding-huruf.mp3", 31.10, 0.35),
    ("ui/pop-kecil.mp3", 35.45, 0.35),                 # "masalah" end button
]
MUSIC_VOL = 0.22


def run(cmd, **kw):
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def prep():
    PUB.mkdir(parents=True, exist_ok=True)
    q = ["ffmpeg", "-loglevel", "error", "-y"]
    run(q + ["-i", SRC, "-vf", "scale=1080:1920:flags=lanczos,eq=contrast=1.05:saturation=1.08,unsharp=5:5:0.6",
             "-an", "-r", "30", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-g", "15", PUB / "speaker.mp4"])
    run(q + ["-ss", "1.5", "-t", "2.4", "-i", BROLL, "-vf",
             "scale=-2:1920:flags=lanczos,crop=1080:1920,eq=saturation=0.95:gamma=0.97",
             "-an", "-r", "30", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-g", "15", PUB / "broll.mp4"])
    for fnt in ("Inter-Black.otf", "Inter-ExtraBold.otf"):
        (PUB / fnt).write_bytes((FONTS / fnt).read_bytes())
    words = json.loads(WORDS.read_text())
    caps = [{"text": (" " if i else "") + w["text"], "startMs": round(w["start"] * 1000),
             "endMs": round(w["end"] * 1000), "timestampMs": None, "confidence": None}
            for i, w in enumerate(words)]
    (PUB / "captions.json").write_text(json.dumps(caps, indent=0))


def render():
    run(["npx", "remotion", "render", "Edit01", VISUAL, "--concurrency=4", "--crf=16", "--log=error"], cwd=RM)


def mix():
    inputs = [SRC, MUSIC] + [SFX / f for f, _, _ in SFX_CUES]
    a = [
        "[0:a]aresample=48000,highpass=f=80,lowpass=f=14000,"
        "acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=3,asplit=2[voice][key]",
        f"[1:a]aresample=48000,atrim=0:{DUR},asetpts=PTS-STARTPTS,volume={MUSIC_VOL},"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={DUR - 1.5}:d=1.5[mus]",
        "[mus][key]sidechaincompress=threshold=0.04:ratio=6:attack=15:release=350[musd]",
    ]
    labels = ["[voice]", "[musd]"]
    for i, (_, t, vol) in enumerate(SFX_CUES):
        ms = int(t * 1000)
        a.append(f"[{i + 2}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},volume={vol}[s{i}]")
        labels.append(f"[s{i}]")
    a.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0,"
             "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]")
    vi = len(inputs)  # Remotion visual goes last
    cmd = ["ffmpeg", "-loglevel", "error", "-y"]
    for p in inputs + [VISUAL]:
        cmd += ["-i", p]
    cmd += ["-filter_complex", ";".join(a), "-map", f"{vi}:v", "-map", "[a]", "-t", DUR,
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", HERE / "final.mp4"]
    run(cmd)
    print("ok:", HERE / "final.mp4")


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("prep", prep), ("render", render), ("mix", mix)):
        if step in (name, "all"):
            fn()
