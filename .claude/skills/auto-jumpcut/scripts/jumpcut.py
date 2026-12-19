#!/usr/bin/env python3
"""Automatic jump cuts: remove silences, dead air and filler words from talking videos.

Two modes
  words  (default) keep only the spans where whisper heard words; gaps longer than
         --max-gap are cut. Filler words (um, uh, eh, emm, anu ...) are dropped too.
         Needs words.json (from video-clipper `transcribe`), or pass --transcribe.
  audio  language-free: cut wherever ffmpeg silencedetect finds silence.

Examples
  python3 jumpcut.py talk.mp4 -o talk_cut.mp4 --transcribe --lang id
  python3 jumpcut.py talk.mp4 -o talk_cut.mp4 --words talk_clips/words.json
  python3 jumpcut.py talk.mp4 -o talk_cut.mp4 --mode audio --noise -35
  python3 jumpcut.py talk.mp4 -o x.mp4 --dry-run          # only report/EDL, no render

Writes OUT, OUT.edl.json (kept spans) and, in words mode, OUT.words.json: the word
timings remapped onto the cut timeline, ready for captions (video-clipper --words).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLIPPER = HERE.parent.parent / "video-clipper" / "scripts" / "clipper.py"

FILLERS = {
    # English
    "um", "umm", "uh", "uhh", "uhm", "erm", "er", "ah", "ahh", "hmm", "hm", "mm", "mmm", "eh",
    # Indonesian
    "em", "emm", "emmm", "ehm", "eee", "ee", "anu", "eung", "hmmm",
}


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
                        "-show_streams", str(path)], capture_output=True, text=True)
    if r.returncode:
        die(f"ffprobe failed on {path}: {r.stderr.strip()}")
    d = json.loads(r.stdout)
    return {"duration": float(d["format"]["duration"]),
            "has_video": any(s["codec_type"] == "video" for s in d["streams"]),
            "has_audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def norm(w):
    return re.sub(r"[^\w]", "", w.lower(), flags=re.UNICODE)


def merge(spans, gap):
    out = []
    for s, e in sorted(spans):
        if out and s - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


# ------------------------------------------------------------------ spans
def spans_from_words(words, a, duration):
    keep, dropped = [], []
    for w in words:
        if a.cut_fillers and norm(w["text"]) in FILLERS:
            dropped.append(w)
            continue
        keep.append([w["start"], w["end"]])
    spans = merge(keep, a.max_gap)
    spans = [[max(0, s - a.pad), min(duration, e + a.pad)] for s, e in spans]
    return merge(spans, 0.0), dropped


def spans_from_audio(video, a, duration):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn",
                        "-af", f"silencedetect=noise={a.noise}dB:d={a.max_gap}", "-f", "null", "-"],
                       capture_output=True, text=True)
    sil, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            start = float(m.group(1))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            sil.append((start, float(m.group(1))))
            start = None
    if start is not None:
        sil.append((start, duration))
    spans, cur = [], 0.0
    for s, e in sil:
        # keep a little of the silence on each side so words are not clipped
        s2, e2 = s + a.pad, e - a.pad
        if s2 > cur:
            spans.append([cur, s2])
        cur = max(cur, e2)
    if cur < duration:
        spans.append([cur, duration])
    return merge([sp for sp in spans if sp[1] - sp[0] > 0.05], 0.0)


def drop_short(spans, min_keep):
    return [s for s in spans if s[1] - s[0] >= min_keep]


def remap_words(words, spans, dropped_ids):
    out, offset_spans, t = [], [], 0.0
    for s, e in spans:
        offset_spans.append((s, e, t))
        t += e - s
    for w in words:
        if id(w) in dropped_ids:
            continue
        mid = (w["start"] + w["end"]) / 2
        for s, e, o in offset_spans:
            if s <= mid <= e:
                out.append({"text": w["text"], "start": round(max(w["start"], s) - s + o, 3),
                            "end": round(min(w["end"], e) - s + o, 3)})
                break
    return out


# ----------------------------------------------------------------- render
def render(video, spans, out, info, a):
    fade = a.audio_fade
    parts, labels = [], []
    for i, (s, e) in enumerate(spans):
        if info["has_video"]:
            parts.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}]")
        if info["has_audio"]:
            d = e - s
            f = min(fade, d / 3)
            parts.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS,"
                         f"afade=t=in:st=0:d={f:.3f},afade=t=out:st={d - f:.3f}:d={f:.3f}[a{i}]")
        labels.append((f"[v{i}]" if info["has_video"] else "") + (f"[a{i}]" if info["has_audio"] else ""))
    n = len(spans)
    parts.append("".join(labels) + f"concat=n={n}:v={int(info['has_video'])}:a={int(info['has_audio'])}"
                 + ("[v]" if info["has_video"] else "") + ("[a]" if info["has_audio"] else ""))
    script = Path(str(out) + ".filter.txt")
    script.write_text(";\n".join(parts))
    cmd = ["ffmpeg", "-loglevel", "error", "-stats", "-y", "-i", str(video),
           "-filter_complex_script", str(script)]
    if info["has_video"]:
        cmd += ["-map", "[v]", "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf),
                "-pix_fmt", "yuv420p"]
    if info["has_audio"]:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd)
    script.unlink(missing_ok=True)
    if r.returncode:
        die("ffmpeg render failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--mode", choices=["words", "audio"], default="words")
    ap.add_argument("--words", help="words.json (default: <video>_clips/words.json)")
    ap.add_argument("--transcribe", action="store_true", help="run video-clipper transcribe first")
    ap.add_argument("--lang", default="auto", help="for --transcribe: auto, en, id, ...")
    ap.add_argument("--max-gap", type=float, default=0.45,
                    help="pauses longer than this (s) are cut. 0.3 = fast/TikTok, 0.6-0.8 = relaxed")
    ap.add_argument("--pad", type=float, default=0.08, help="breathing room kept around speech (s)")
    ap.add_argument("--min-keep", type=float, default=0.25, help="drop kept spans shorter than this (s)")
    ap.add_argument("--keep-fillers", dest="cut_fillers", action="store_false")
    ap.add_argument("--noise", type=float, default=-35, help="audio mode: silence threshold in dB")
    ap.add_argument("--audio-fade", type=float, default=0.012, help="click-free fade at each join (s)")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    video = Path(a.video).resolve()
    if not video.exists():
        die(f"no such file: {video}")
    info = probe(video)
    dur = info["duration"]
    out = Path(a.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    words, dropped = [], []
    if a.mode == "words":
        wpath = Path(a.words) if a.words else video.parent / f"{video.stem}_clips" / "words.json"
        if a.transcribe or not wpath.exists():
            if not a.transcribe:
                die(f"no transcript at {wpath}: pass --transcribe (or --words, or --mode audio)")
            if not CLIPPER.exists():
                die(f"video-clipper not found at {CLIPPER}")
            r = subprocess.run([sys.executable, str(CLIPPER), "transcribe", str(video), "--lang", a.lang,
                                "--workdir", str(wpath.parent)], capture_output=True, text=True)
            if r.returncode:
                die(f"transcribe failed:\n{r.stderr[-1500:]}")
            print(r.stderr.strip(), file=sys.stderr)
        words = json.loads(wpath.read_text())
        if not words:
            die("transcript has no words; try --mode audio")
        spans, dropped = spans_from_words(words, a, dur)
    else:
        if not info["has_audio"]:
            die("audio mode needs an audio track")
        spans = spans_from_audio(video, a, dur)

    spans = drop_short(spans, a.min_keep)
    if not spans:
        die("nothing left to keep; loosen --max-gap / --noise")
    kept = sum(e - s for s, e in spans)
    edl = {"source": str(video), "mode": a.mode, "max_gap": a.max_gap, "pad": a.pad,
           "source_duration": round(dur, 2), "output_duration": round(kept, 2),
           "removed_seconds": round(dur - kept, 2), "removed_percent": round(100 * (1 - kept / dur), 1),
           "cuts": len(spans) - 1 + (spans[0][0] > 0.05) + (spans[-1][1] < dur - 0.05),
           "fillers_removed": [f"{w['text']}@{w['start']:.2f}" for w in dropped],
           "spans": [[round(s, 3), round(e, 3)] for s, e in spans]}
    Path(str(out) + ".edl.json").write_text(json.dumps(edl, indent=1, ensure_ascii=False))
    if words:
        new_words = remap_words(words, spans, {id(w) for w in dropped})
        Path(str(out) + ".words.json").write_text(json.dumps(new_words, indent=1, ensure_ascii=False))

    if not a.dry_run:
        render(video, spans, out, info, a)
        edl["output_duration"] = round(probe(out)["duration"], 2)
    summary = {k: v for k, v in edl.items() if k != "spans"}
    summary["file"] = None if a.dry_run else str(out)
    summary["edl"] = str(out) + ".edl.json"
    if words:
        summary["words"] = str(out) + ".words.json"
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
