#!/usr/bin/env python3
"""Edit 01: talking-head short, 'copy gue 100%' (render script).

Uses: video-clipper (captions), stock-footage (B-roll from Pixabay), assets/sfx, assets/musik.
Run from this folder: python3 edit.py  ->  final.mp4
"""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / ".claude/skills/video-clipper/scripts"))
import clipper  # noqa: E402

SRC = HERE / "source.mp4"
WORDS = HERE / "work/words.json"
BROLL = HERE / "broll/uang-dihitung.mp4"
MUSIC = ROOT / "assets/musik/hiphop-energik.mp3"
SFX = ROOT / "assets/sfx"
W, H = 1080, 1920
DUR = 36.1

# punch-in zooms on the key words (start, end, zoom)
ZOOMS = [(12.58, 13.78, 1.06),   # consistency
         (14.04, 15.30, 1.06),   # authority
         (31.05, 32.92, 1.06)]   # authority (2nd)
BROLL_AT, BROLL_DUR, BROLL_FROM = 24.0, 1.75, 1.5  # "puluhan ribu dolar, dan lain-lain"

# (file, start time, volume)
SFX_CUES = [
    ("transisi/whoosh-cepat-01.mp3", 0.00, 0.35),
    ("ketegangan/riser-pendek.mp3", 9.60, 0.22),       # "tapi just know ..." builds to consistency
    ("impact/cinematic-hit.mp3", 12.58, 0.40),         # consistency
    ("impact/kick-drum.mp3", 14.04, 0.55),             # authority
    ("transisi/whoosh-tipis.mp3", 23.80, 0.35),        # into B-roll
    ("ui/kasir-cha-ching.mp3", 24.25, 0.30),           # dolar
    ("transisi/whoosh-tipis.mp3", 25.60, 0.25),        # back to speaker
    ("teks/ding-huruf.mp3", 31.05, 0.40),              # authority (2nd)
    ("ui/pop-kecil.mp3", 35.45, 0.35),                 # "masalah" end button
]
MUSIC_VOL = 0.22


def build_captions():
    words = json.loads(WORDS.read_text())
    a = SimpleNamespace(caption_scale=1.0, caption_y=0.24, highlight="FFD400", hook=None, hook_seconds=0,
                        captions=True, uppercase=True, pop=True, words_per_caption=3)
    ass = HERE / "captions.ass"
    ass.write_text(clipper.build_ass(words, W, H, a, DUR))
    return ass


def main():
    ass = build_captions()
    zexpr = "+".join(f"between(t,{s},{e})*{z - 1:.3f}" for s, e, z in ZOOMS)
    Z = f"(1+{zexpr})"
    fx = clipper.filter_escape
    v = (
        f"[0:v]scale={W}:{H}:flags=lanczos,eq=contrast=1.04:saturation=1.06,unsharp=5:5:0.5,"
        f"scale=w='trunc({W}*{Z}/2)*2':h='trunc({H}*{Z}/2)*2':eval=frame:flags=bicubic,"
        f"crop={W}:{H}:(iw-{W})/2:(ih-{H})*0.30,setsar=1,format=yuv420p[main];"
        f"[1:v]trim=start={BROLL_FROM}:duration={BROLL_DUR},setpts=PTS-STARTPTS+{BROLL_AT}/TB,"
        f"scale=-2:{H}:flags=lanczos,crop={W}:{H},eq=saturation=0.95:gamma=0.97,setsar=1,format=yuv420p[br];"
        f"[main][br]overlay=0:0:eof_action=pass:enable='between(t,{BROLL_AT},{BROLL_AT + BROLL_DUR})'[v1];"
        f"[v1]ass='{fx(ass)}':fontsdir='{fx(clipper.FONTS_DIR)}',format=yuv420p[v]"
    )
    inputs = [str(SRC), str(BROLL), str(MUSIC)] + [str(SFX / f) for f, _, _ in SFX_CUES]
    a = [
        "[0:a]aresample=48000,highpass=f=80,lowpass=f=14000,"
        "acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=3,asplit=2[voice][key]",
        f"[2:a]aresample=48000,atrim=0:{DUR},asetpts=PTS-STARTPTS,volume={MUSIC_VOL},"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={DUR - 1.5}:d=1.5[mus]",
        "[mus][key]sidechaincompress=threshold=0.04:ratio=6:attack=15:release=350[musd]",
    ]
    labels = ["[voice]", "[musd]"]
    for i, (_, t, vol) in enumerate(SFX_CUES):
        ms = int(t * 1000)
        a.append(f"[{i + 3}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},volume={vol}[s{i}]")
        labels.append(f"[s{i}]")
    a.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0,"
             "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]")
    script = HERE / "filter.txt"
    script.write_text(v + ";\n" + ";\n".join(a))
    cmd = ["ffmpeg", "-loglevel", "error", "-stats", "-y"]
    for p in inputs:
        cmd += ["-i", p]
    cmd += ["-filter_complex_script", str(script), "-map", "[v]", "-map", "[a]", "-t", str(DUR),
            "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(HERE / "final.mp4")]
    subprocess.run(cmd, check=True)
    print("ok:", HERE / "final.mp4")


if __name__ == "__main__":
    main()
