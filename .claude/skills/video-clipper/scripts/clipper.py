#!/usr/bin/env python3
"""Free local video clipper: transcribe -> pick moments -> cut, reframe, caption.

Subcommands
  probe       VIDEO                         show duration, size, fps, audio
  transcribe  VIDEO [--lang auto|en|id|...] [--model small] [--workdir DIR]
  cut         VIDEO --start T --end T -o OUT [render options]
  batch       VIDEO --plan clips.json [render options]

Times accept seconds (83.5), mm:ss(.s) (1:23.5) or hh:mm:ss(.s).
Only needs ffmpeg/ffprobe, python3 and, for transcription, the hyperframes CLI
(npx hyperframes works too). Nothing is uploaded anywhere.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
FONTS_DIR = SKILL_DIR / "assets" / "fonts"
FONT_NAME = "Inter"

FORMATS = {"vertical": (1080, 1920), "square": (1080, 1080), "landscape": (1920, 1080)}


# ----------------------------------------------------------------- helpers
def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, **kw):
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        die(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}")
    return r


def parse_time(t):
    if isinstance(t, (int, float)):
        return float(t)
    t = str(t).strip()
    parts = t.split(":")
    try:
        secs = 0.0
        for p in parts:
            secs = secs * 60 + float(p)
        return secs
    except ValueError:
        die(f"bad time: {t!r}")


def fmt_time(s):
    m, s = divmod(max(s, 0), 60)
    h, m = divmod(int(m), 60)
    return f"{h}:{m:02d}:{s:04.1f}" if h else f"{m:02d}:{s:04.1f}"


def probe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True)
    if r.returncode != 0:
        die(f"ffprobe could not read {path}: {r.stderr.strip()}")
    data = json.loads(r.stdout)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    info = {"duration": float(data["format"].get("duration", 0)), "has_audio": a is not None}
    if v:
        w, h = int(v["width"]), int(v["height"])
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = abs(int(float(sd["rotation"])))
        rot = rot or abs(int(v.get("tags", {}).get("rotate", 0) or 0))
        if rot in (90, 270):
            w, h = h, w
        num, den = (v.get("avg_frame_rate") or "30/1").split("/")
        fps = float(num) / float(den) if float(den) else 30.0
        info.update(width=w, height=h, fps=round(fps, 3))
    return info


def default_workdir(video):
    v = Path(video).resolve()
    return v.parent / f"{v.stem}_clips"


def slug(s, n=40):
    s = re.sub(r"[^\w\s-]", "", s.lower(), flags=re.UNICODE)
    s = re.sub(r"[\s_-]+", "-", s).strip("-")
    return s[:n].strip("-") or "clip"


def hyperframes_cmd():
    if shutil.which("hyperframes"):
        return ["hyperframes"]
    if shutil.which("npx"):
        return ["npx", "-y", "hyperframes"]
    die("hyperframes CLI not found: npm i -g hyperframes")


# ------------------------------------------------------------ transcribe
COMMON_LANGS = {"en", "id", "ms", "jv", "su", "es", "pt", "fr", "de", "it", "nl", "ru", "tr", "ar",
                "hi", "ja", "ko", "zh", "th", "vi", "tl"}


def group_lines(words, pause=0.6, max_words=22):
    """Group word timings into readable lines, breaking at sentence ends and pauses."""
    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end_sentence = re.search(r"[.!?…]$", w["text"])
        gap = (nxt["start"] - w["end"]) if nxt else 99
        if nxt is None or end_sentence or gap >= pause or len(cur) >= max_words:
            lines.append({
                "start": round(cur[0]["start"], 2),
                "end": round(cur[-1]["end"], 2),
                "text": " ".join(x["text"] for x in cur).strip(),
                "pause_after": round(gap, 2) if nxt else None,
            })
            cur = []
    return lines


def cmd_transcribe(a):
    video = Path(a.video).resolve()
    if not video.exists():
        die(f"no such file: {video}")
    wd = Path(a.workdir).resolve() if a.workdir else default_workdir(video)
    wd.mkdir(parents=True, exist_ok=True)
    audio = wd / "audio.wav"
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(audio)])

    env = dict(os.environ, NODE_USE_ENV_PROXY="1")
    lang = (a.lang or "auto").lower()
    lang = {"english": "en", "inggris": "en", "indonesia": "id", "indonesian": "id"}.get(lang, lang)
    model = a.model or ("small.en" if lang == "en" else "small")
    if lang != "en" and model.endswith(".en"):
        die(f"model {model} is English-only; use a multilingual model (e.g. small) for lang={lang}")
    a.model = model
    cmd = hyperframes_cmd() + ["transcribe", str(audio), "--json", "-m", model]
    if lang != "auto":
        cmd += ["-l", lang]
    if a.engine:
        cmd += ["-e", a.engine]
    print(f"transcribing with whisper '{a.model}' (lang={lang}) ...", file=sys.stderr)
    r = subprocess.run(cmd, cwd=wd, env=env, capture_output=True, text=True)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        die(f"transcribe failed:\n{r.stdout}\n{r.stderr[-2000:]}")
    if not res.get("ok"):
        die(f"transcribe failed: {res.get('error')}")
    src = Path(res.get("transcriptPath") or wd / "transcript.json")
    words = json.loads(src.read_text())
    words = [{"text": w["text"].strip(), "start": float(w["start"]), "end": float(w["end"])}
             for w in words if w.get("text", "").strip()]
    (wd / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1))

    lines = group_lines(words)
    (wd / "segments.json").write_text(json.dumps(lines, ensure_ascii=False, indent=1))
    with open(wd / "segments.txt", "w") as f:
        for ln in lines:
            f.write(f"[{fmt_time(ln['start'])} - {fmt_time(ln['end'])}] {ln['text']}\n")
    audio.unlink(missing_ok=True)
    detected = res.get("detectedLanguage")
    warning = None
    if lang == "auto" and detected and detected not in COMMON_LANGS:
        warning = (f"auto-detect picked '{detected}', which is unusual; the transcript may be poor. "
                   f"Re-run with --lang id or --lang en (or the right code).")
        print(f"warning: {warning}", file=sys.stderr)
    info = probe(video)
    print(json.dumps({
        "ok": True, "warning": warning, "language": res.get("detectedLanguage") or lang, "model": model, "workdir": str(wd), "words": len(words), "lines": len(lines),
        "duration": round(info["duration"], 2),
        "segments_txt": str(wd / "segments.txt"), "words_json": str(wd / "words.json"),
    }, indent=1))


# ---------------------------------------------------------------- captions
def ass_escape(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")")


def ass_ts(s):
    s = max(s, 0)
    h = int(s // 3600)
    m = int(s % 3600 // 60)
    return f"{h}:{m:02d}:{s % 60:05.2f}"


def chunk_words(words, max_words, pause=0.45, max_chars=22):
    chunks, cur = [], []
    for i, w in enumerate(words):
        if cur:
            gap = w["start"] - cur[-1]["end"]
            chars = sum(len(x["text"]) + 1 for x in cur) + len(w["text"])
            if (len(cur) >= max_words or gap >= pause or chars > max_chars
                    or re.search(r"[.!?,;:…]$", cur[-1]["text"])):
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return chunks


def hex_to_ass(c):
    c = c.lstrip("#")
    if len(c) != 6:
        die(f"bad colour {c!r}, use RRGGBB")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def build_ass(words, W, H, a, duration):
    base = round(W * (0.074 if W < H else 0.05))
    size = round(base * a.caption_scale)
    margin_v = round(H * (a.caption_y if a.caption_y is not None else (0.30 if H > W else 0.12)))
    hi = hex_to_ass(a.highlight)
    white = "&H00FFFFFF"
    out = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{FONT_NAME} Black,{size},{white},{white},&H00000000,&H64000000,"
        f"0,0,0,0,100,100,0,0,1,{max(3, size // 12)},{max(2, size // 25)},2,60,60,{margin_v},1",
        f"Style: Hook,{FONT_NAME} Black,{round(size * 0.8)},&H00000000,{white},&H00FFFFFF,&H00FFFFFF,"
        f"0,0,0,0,100,100,0,0,3,{max(10, size // 5)},0,8,80,80,{round(H * 0.11)},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if a.hook:
        hook_end = duration if a.hook_seconds <= 0 else min(a.hook_seconds, duration)
        out.append(f"Dialogue: 1,{ass_ts(0)},{ass_ts(hook_end)},Hook,,0,0,0,,"
                   r"{\fad(150,200)}" + ass_escape(a.hook))
    if a.captions and words:
        up = (lambda s: s.upper()) if a.uppercase else (lambda s: s)
        events = []
        for ch in chunk_words(words, a.words_per_caption):
            for i, w in enumerate(ch):
                start = w["start"]
                end = ch[i + 1]["start"] if i + 1 < len(ch) else min(ch[-1]["end"] + 0.25, duration)
                events.append((start, end, ch, i))
        # never let two caption events overlap on screen
        for k in range(len(events) - 1):
            s, e, ch, i = events[k]
            events[k] = (s, min(e, events[k + 1][0]), ch, i)
        for start, end, ch, i in events:
            if end - start < 0.04:
                continue
            parts = []
            for j, x in enumerate(ch):
                t = ass_escape(up(x["text"]))
                if j == i:
                    pop = r"\fscx112\fscy112\t(0,90,\fscx100\fscy100)" if a.pop else ""
                    parts.append(r"{\c" + hi + pop + "}" + t + r"{\r}")
                else:
                    parts.append(t)
            out.append(f"Dialogue: 0,{ass_ts(start)},{ass_ts(end)},Cap,,0,0,0,," + " ".join(parts))
    return "\n".join(out) + "\n"


def words_in_range(words_path, start, end):
    if not words_path or not Path(words_path).exists():
        return []
    ws = json.loads(Path(words_path).read_text())
    res = []
    for w in ws:
        if w["end"] <= start or w["start"] >= end:
            continue
        res.append({"text": w["text"], "start": max(w["start"], start) - start,
                    "end": min(w["end"], end) - start})
    return res


# ------------------------------------------------------------------ render
def filter_escape(p):
    return str(p).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def face_filter(video, start, end, out, W, H, a):
    """Face-tracking crop using the face-reframe skill."""
    mod = SKILL_DIR.parent / "face-reframe" / "scripts"
    if not (mod / "reframe.py").exists():
        die("--fit face needs the face-reframe skill next to video-clipper")
    sys.path.insert(0, str(mod))
    import reframe  # noqa: E402
    info = reframe.compute_path(video, start, end, aspect=W / H, zoom=a.zoom)
    cmdfile = Path(str(out) + ".sendcmd.txt")
    cmdfile.write_text(reframe.sendcmd_text(info, end - start, "crop"))
    p0 = info["path"][0]
    f = (f"[0:v]sendcmd=f='{filter_escape(cmdfile)}',"
         f"crop=w={info['crop_w']}:h={info['crop_h']}:x={int(p0['x'])}:y={int(p0['y'])},"
         f"scale={W}:{H}:flags=lanczos,setsar=1[v0]")
    return f, cmdfile


def video_filter(info, a):
    if a.format == "original":
        W = info["width"] - info["width"] % 2
        H = info["height"] - info["height"] % 2
        return f"[0:v]scale={W}:{H},setsar=1[v0]", W, H
    W, H = FORMATS[a.format]
    if a.fit == "crop":
        x = min(max(a.x, 0.0), 1.0)
        y = min(max(a.y, 0.0), 1.0)
        f = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
             f"crop={W}:{H}:(iw-{W})*{x}:(ih-{H})*{y},setsar=1[v0]")
    else:  # blur: whole frame fitted, blurred copy behind
        f = (f"[0:v]split=2[bg][fg];"
             f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
             f"boxblur=luma_radius=40:luma_power=2,eq=brightness=-0.08[bgb];"
             f"[fg]scale={W}:{H}:force_original_aspect_ratio=decrease[fgs];"
             f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]")
    return f, W, H


def render(video, start, end, out, a, words_path):
    info = probe(video)
    if "width" not in info:
        die("input has no video stream")
    end = min(end, info["duration"]) if info["duration"] else end
    if end <= start:
        die(f"end ({end}) must be after start ({start})")
    dur = end - start
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    cmdfile = None
    if a.fit == "face" and a.format != "original":
        W, H = FORMATS[a.format]
        vf, cmdfile = face_filter(video, start, end, out, W, H, a)
    else:
        vf, W, H = video_filter(info, a)
    words = words_in_range(words_path, start, end) if a.captions else []
    chain = vf
    ass_path = None
    if words or a.hook:
        ass_path = out.with_suffix(".ass")
        ass_path.write_text(build_ass(words, W, H, a, dur))
        chain += (f";[v0]ass='{filter_escape(ass_path)}':fontsdir='{filter_escape(FONTS_DIR)}'"
                  f",format=yuv420p[v]")
    else:
        chain += ";[v0]format=yuv420p[v]"
    if a.fade > 0:
        chain = chain[:-3] + f",fade=t=in:st=0:d={a.fade},fade=t=out:st={max(dur - a.fade, 0):.3f}:d={a.fade}[v]"

    cmd = ["ffmpeg", "-loglevel", "error", "-stats", "-y", "-ss", f"{start:.3f}", "-i", str(video),
           "-t", f"{dur:.3f}", "-filter_complex", chain, "-map", "[v]"]
    if info["has_audio"]:
        af = []
        if a.loudnorm:
            af.append("loudnorm=I=-14:TP=-1.5:LRA=11")
        if a.fade > 0:
            af += [f"afade=t=in:st=0:d={a.fade}", f"afade=t=out:st={max(dur - a.fade, 0):.3f}:d={a.fade}"]
        cmd += ["-map", "0:a:0"]
        if af:
            cmd += ["-af", ",".join(af)]
        cmd += ["-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    fps = min(info.get("fps") or 30, 60)
    cmd += ["-r", f"{fps}", "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    run(cmd)
    if cmdfile:
        cmdfile.unlink(missing_ok=True)
    if ass_path and not a.keep_ass:
        ass_path.unlink(missing_ok=True)
    got = probe(out)
    return {"file": str(out), "start": round(start, 2), "end": round(end, 2),
            "duration": round(got["duration"], 2), "size": f"{got.get('width')}x{got.get('height')}",
            "caption_words": len(words)}


def resolve_words(a, video):
    if not a.captions:
        return None
    p = Path(a.words) if a.words else default_workdir(video) / "words.json"
    if not p.exists():
        print(f"note: no transcript at {p}; rendering without captions "
              f"(run `transcribe` first or pass --words)", file=sys.stderr)
        return None
    return p


def cmd_cut(a):
    words = resolve_words(a, a.video)
    res = render(a.video, parse_time(a.start), parse_time(a.end), a.output, a, words)
    print(json.dumps(res, indent=1, ensure_ascii=False))


def cmd_batch(a):
    plan = json.loads(Path(a.plan).read_text())
    clips = plan["clips"] if isinstance(plan, dict) else plan
    outdir = Path(a.outdir) if a.outdir else default_workdir(a.video) / "clips"
    words = resolve_words(a, a.video)
    results = []
    base_hook = a.hook
    for i, c in enumerate(clips, 1):
        a.hook = c.get("hook", base_hook)
        name = f"{i:02d}-{slug(c.get('title', f'clip-{i}'))}.mp4"
        print(f"[{i}/{len(clips)}] {name}", file=sys.stderr)
        r = render(a.video, parse_time(c["start"]), parse_time(c["end"]), outdir / name, a, words)
        r["title"] = c.get("title")
        results.append(r)
    (outdir / "clips.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    print(json.dumps({"ok": True, "outdir": str(outdir.resolve()), "clips": results}, indent=1, ensure_ascii=False))


def cmd_probe(a):
    print(json.dumps(probe(a.video), indent=1))


# -------------------------------------------------------------------- main
def add_render_opts(p):
    p.add_argument("--format", choices=["vertical", "square", "landscape", "original"], default="vertical")
    p.add_argument("--fit", choices=["crop", "face", "blur"], default="crop",
                   help="crop: fixed crop (--x/--y); face: crop follows the speaker's face "
                        "(face-reframe skill); blur: whole frame over a blurred copy")
    p.add_argument("--zoom", type=float, default=1.0, help="--fit face: >1 crops tighter")
    p.add_argument("--x", type=float, default=0.5, help="crop focus, 0=left 0.5=centre 1=right")
    p.add_argument("--y", type=float, default=0.5, help="crop focus, 0=top 1=bottom")
    p.add_argument("--no-captions", dest="captions", action="store_false")
    p.add_argument("--words", help="words.json from transcribe (default: <video>_clips/words.json)")
    p.add_argument("--words-per-caption", type=int, default=3)
    p.add_argument("--highlight", default="FFD400", help="active word colour, RRGGBB")
    p.add_argument("--caption-scale", type=float, default=1.0)
    p.add_argument("--caption-y", type=float, help="bottom margin as fraction of height")
    p.add_argument("--no-uppercase", dest="uppercase", action="store_false")
    p.add_argument("--no-pop", dest="pop", action="store_false")
    p.add_argument("--hook", help="title text shown at the top")
    p.add_argument("--hook-seconds", type=float, default=0, help="0 = whole clip")
    p.add_argument("--fade", type=float, default=0.0)
    p.add_argument("--no-loudnorm", dest="loudnorm", action="store_false")
    p.add_argument("--crf", type=int, default=20)
    p.add_argument("--preset", default="veryfast")
    p.add_argument("--keep-ass", action="store_true")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe"); p.add_argument("video"); p.set_defaults(fn=cmd_probe)

    p = sub.add_parser("transcribe")
    p.add_argument("video")
    p.add_argument("--lang", default="auto",
                   help="auto (detect), en, id, or any whisper language code (ja, ms, es, ...)")
    p.add_argument("--model", help="default: small.en for en, small otherwise. "
                   "tiny, base, small, medium, large-v3 (+ .en variants for English)")
    p.add_argument("--engine", help="auto, whisper, parakeet")
    p.add_argument("--workdir")
    p.set_defaults(fn=cmd_transcribe)

    p = sub.add_parser("cut")
    p.add_argument("video"); p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("-o", "--output", required=True)
    add_render_opts(p); p.set_defaults(fn=cmd_cut)

    p = sub.add_parser("batch")
    p.add_argument("video"); p.add_argument("--plan", required=True); p.add_argument("--outdir")
    add_render_opts(p); p.set_defaults(fn=cmd_batch)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
