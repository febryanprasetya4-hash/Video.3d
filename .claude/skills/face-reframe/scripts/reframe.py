#!/usr/bin/env python3
"""Face-tracking reframe: turn landscape footage into 9:16 (or any aspect) that follows the speaker.

  python3 reframe.py VIDEO -o OUT.mp4                       # whole video -> 1080x1920
  python3 reframe.py VIDEO -o OUT.mp4 --start 1:20 --end 2:05
  python3 reframe.py VIDEO -o OUT.mp4 --aspect 1:1 --size 1080x1080
  python3 reframe.py VIDEO -o DEBUG.mp4 --debug              # full frame with the crop box drawn

How it works: samples frames (default 6/s), detects faces with OpenCV YuNet, follows the
main face (largest, confident, and close to where the camera already is), holds still while
the face stays inside a dead zone, smooths the motion, snaps on scene cuts, then crops every
frame with ffmpeg (sendcmd) so audio and quality are untouched.

Also importable: compute_path() and sendcmd_text() are used by video-clipper (--fit face).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "assets" / "face_detection_yunet_2023mar.onnx"
MODEL_URL = ("https://huggingface.co/opencv/face_detection_yunet/resolve/main/"
             "face_detection_yunet_2023mar.onnx")


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def need_cv2():
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        die("needs OpenCV: pip install opencv-python-headless numpy")
    if not MODEL.exists():
        die(f"face model missing at {MODEL}; download it from {MODEL_URL}")
    import cv2
    return cv2


def parse_time(t):
    if t is None:
        return None
    if isinstance(t, (int, float)):
        return float(t)
    secs = 0.0
    for p in str(t).split(":"):
        secs = secs * 60 + float(p)
    return secs


def parse_ratio(s):
    a, b = s.replace("x", ":").split(":")
    return float(a) / float(b)


# ------------------------------------------------------------- analysis
def compute_path(video, start=0.0, end=None, aspect=9 / 16, zoom=1.0, sample_fps=6.0,
                 deadzone=0.07, smooth=0.5, headroom=0.12, min_conf=0.6, log=True):
    """Return dict with crop size and a list of samples (t relative to start, x, y top-left)."""
    cv2 = need_cv2()
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        die(f"OpenCV cannot open {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nframes = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    total = nframes / fps if nframes else None
    end = end if end is not None else (total or 1e9)

    ch = H / zoom
    cw = ch * aspect
    if cw > W:
        cw = W
        ch = W / aspect
    cw, ch = int(cw) // 2 * 2, int(ch) // 2 * 2

    scale = 640 / max(W, H) if max(W, H) > 640 else 1.0
    sw, sh = int(W * scale), int(H * scale)
    det = cv2.FaceDetectorYN.create(str(MODEL), "", (sw, sh), min_conf, 0.3, 5000)

    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    step = max(1, round(fps / sample_fps))
    samples, prev_hist, prev_c = [], None, None  # noqa
    idx = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t > end:
            break
        if idx % step:
            idx += 1
            continue
        idx += 1
        ok, frame = cap.retrieve()
        if not ok:
            break
        small = cv2.resize(frame, (sw, sh))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [32, 32], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        cut = prev_hist is not None and cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL) < 0.55
        prev_hist = hist

        _, faces = det.detect(small)
        best = None
        if faces is not None and len(faces):
            cands = []
            for f in faces:
                x, y, w, h, conf = f[0] / scale, f[1] / scale, f[2] / scale, f[3] / scale, f[-1]
                c = (x + w / 2, y + h / 2)
                s = w * h * conf
                if prev_c is not None and not cut and abs(c[0] - prev_c[0]) < 0.12 * W:
                    s *= 2.0  # stickiness: keep following the same person
                cands.append((s, c, h))
            best = max(cands)
            prev_c = best[1]
        samples.append({"t": round(t - start, 3), "face": best[1] if best else None,
                        "face_h": best[2] if best else None, "cut": bool(cut), "n": 0 if faces is None else len(faces)})
    cap.release()
    if not samples:
        die("no frames read in the requested range")

    # ---- targets: face centre, else hold / centre
    tx, ty = [], []
    last = None
    for s in samples:
        if s["cut"]:
            last = None
        if s["face"]:
            fx, fy = s["face"]
            # sit the face a little above the centre of the crop (eyes near the upper third)
            last = (fx, fy + ch * headroom)
        tx.append(last[0] if last else None)
        ty.append(last[1] if last else None)
    # back-fill leading gaps of each scene with the first face of that scene
    nxt = (None, None)
    for i in range(len(samples) - 1, -1, -1):
        if tx[i] is None:
            tx[i], ty[i] = nxt
        else:
            nxt = (tx[i], ty[i])
        if samples[i]["cut"]:
            nxt = (None, None)
    tx = [W / 2 if v is None else v for v in tx]
    ty = [H / 2 if v is None else v for v in ty]

    # ---- dead zone camera + smoothing, per scene
    def follow(vals, size, dz):
        cam, out = None, []
        for i, v in enumerate(vals):
            if cam is None or samples[i]["cut"]:
                cam = v
            elif abs(v - cam) > dz * size:
                cam += (v - cam) - np.sign(v - cam) * dz * size * 0.5
            out.append(cam)
        return out

    def smooth_seg(vals):
        k = max(1, int(round(smooth * sample_fps)))
        out = list(vals)
        bounds = [0] + [i for i, s in enumerate(samples) if s["cut"]] + [len(vals)]
        for a, b in zip(bounds, bounds[1:]):
            seg = np.array(vals[a:b], dtype=float)
            if len(seg) > 2 and k > 1:
                pad = np.pad(seg, (k, k), mode="edge")
                ker = np.ones(2 * k + 1) / (2 * k + 1)
                seg = np.convolve(pad, ker, mode="same")[k:-k]
            out[a:b] = list(seg)
        return out

    cx = smooth_seg(follow(tx, W, deadzone))
    cy = smooth_seg(follow(ty, H, deadzone))
    path = []
    for s, x, y in zip(samples, cx, cy):
        left = min(max(x - cw / 2, 0), W - cw)
        top = min(max(y - ch / 2, 0), H - ch)
        path.append({"t": s["t"], "x": round(left, 1), "y": round(top, 1), "cut": s["cut"]})
    found = sum(1 for s in samples if s["face"])
    info = {"src_w": W, "src_h": H, "crop_w": cw, "crop_h": ch, "fps": fps,
            "samples": len(samples), "face_coverage": round(found / len(samples), 2),
            "scene_cuts": sum(1 for s in samples if s["cut"]), "path": path}
    if log:
        print(f"faces in {info['face_coverage'] * 100:.0f}% of samples, {info['scene_cuts']} scene cuts, "
              f"crop {cw}x{ch} of {W}x{H}", file=sys.stderr)
    return info


def sendcmd_text(info, duration, target="crop", fps=None):
    """Per-frame interpolated x/y commands for ffmpeg sendcmd."""
    fps = fps or info["fps"] or 30
    path = info["path"]
    lines, j = [], 0
    n = int(duration * fps) + 1
    for i in range(n):
        t = i / fps
        while j + 1 < len(path) and path[j + 1]["t"] <= t:
            j += 1
        a = path[j]
        b = path[j + 1] if j + 1 < len(path) else a
        if b["cut"] or b["t"] == a["t"]:
            x, y = a["x"], a["y"]
        else:
            r = min(max((t - a["t"]) / (b["t"] - a["t"]), 0), 1)
            x, y = a["x"] + (b["x"] - a["x"]) * r, a["y"] + (b["y"] - a["y"]) * r
        lines.append(f"{t:.4f} {target} x {int(x)}, {target} y {int(y)};")
    return "\n".join(lines) + "\n"


def filter_escape(p):
    return str(p).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


# ---------------------------------------------------------------- render
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--start", default="0")
    ap.add_argument("--end")
    ap.add_argument("--aspect", default="9:16")
    ap.add_argument("--size", default="1080x1920", help="output WxH")
    ap.add_argument("--zoom", type=float, default=1.0, help=">1 crops tighter on the face")
    ap.add_argument("--sample-fps", type=float, default=6.0)
    ap.add_argument("--deadzone", type=float, default=0.07, help="fraction of width the face may drift before the camera moves")
    ap.add_argument("--smooth", type=float, default=0.5, help="smoothing window in seconds")
    ap.add_argument("--debug", action="store_true", help="render the full frame with the crop box drawn")
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()

    video = Path(a.video).resolve()
    start, end = parse_time(a.start), parse_time(a.end)
    info = compute_path(video, start, end, parse_ratio(a.aspect), a.zoom, a.sample_fps, a.deadzone, a.smooth)
    dur = (end - start) if end else (info["path"][-1]["t"] + 1 / a.sample_fps)
    out = Path(a.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmdfile = Path(str(out) + ".sendcmd.txt")
    path_json = Path(str(out) + ".path.json")
    path_json.write_text(json.dumps(info, indent=1))
    OW, OH = (int(v) for v in a.size.lower().split("x"))
    cw, ch = info["crop_w"], info["crop_h"]
    p0 = info["path"][0]
    if a.debug:
        cmdfile.write_text(sendcmd_text(info, dur, "drawbox@d"))
        vf = (f"[0:v]sendcmd=f='{filter_escape(cmdfile)}',"
              f"drawbox@d=x={int(p0['x'])}:y={int(p0['y'])}:w={cw}:h={ch}:color=yellow:t=8,"
              f"scale=1280:-2,format=yuv420p[v]")
    else:
        cmdfile.write_text(sendcmd_text(info, dur, "crop"))
        vf = (f"[0:v]sendcmd=f='{filter_escape(cmdfile)}',"
              f"crop=w={cw}:h={ch}:x={int(p0['x'])}:y={int(p0['y'])},"
              f"scale={OW}:{OH}:flags=lanczos,setsar=1,format=yuv420p[v]")
    cmd = ["ffmpeg", "-loglevel", "error", "-stats", "-y", "-ss", f"{start:.3f}", "-i", str(video)]
    if end:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-filter_complex", vf, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", str(a.crf), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd)
    cmdfile.unlink(missing_ok=True)
    if r.returncode:
        die("ffmpeg failed")
    print(json.dumps({"file": str(out), "path": str(path_json), "crop": f"{cw}x{ch}",
                      "face_coverage": info["face_coverage"], "scene_cuts": info["scene_cuts"]}, indent=1))


if __name__ == "__main__":
    main()
