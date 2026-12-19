#!/usr/bin/env python3
"""Generate the backsound library in music_list.tsv with the ElevenLabs Music API.

  python3 generate_music.py               # generate missing tracks, normalise, rebuild catalogue
  python3 generate_music.py --only lofi-santai
  python3 generate_music.py --catalog     # only rebuild catalog.json / KATALOG.md

Needs an ElevenLabs API key: in this cloud environment the network proxy injects it;
elsewhere set ELEVENLABS_API_KEY. Existing files are skipped, so re-running is safe
(and does not spend credits on tracks you already have).
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_192"
TARGET_LUFS = -16  # loud enough to preview; turn it down under dialogue when editing


def load_list():
    rows = []
    for line in (HERE / "music_list.tsv").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, dur, tempo, use, prompt = (line.split("\t") + [""] * 5)[:5]
        rows.append({"nama": name, "durasi": float(dur), "tempo": tempo, "cocok": use, "prompt": prompt})
    return rows


def normalise(p):
    tmp = p.with_suffix(".tmp.mp3")
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(p), "-af",
                        f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11", "-ar", "44100",
                        "-c:a", "libmp3lame", "-b:a", "192k", str(tmp)])
    if r.returncode == 0:
        tmp.replace(p)


def generate(row, key):
    out = HERE / f"{row['nama']}.mp3"
    if out.exists() and out.stat().st_size > 10000:
        return row["nama"], "ada"
    body = {"prompt": row["prompt"], "music_length_ms": int(row["durasi"] * 1000),
            "force_instrumental": True}
    err = ""
    for attempt in range(3):
        req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                     headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = r.read()
            if len(data) < 10000:
                raise RuntimeError(f"audio too small ({len(data)} bytes)")
            out.write_bytes(data)
            normalise(out)
            return row["nama"], "ok"
        except urllib.error.HTTPError as e:
            msg = e.read()[:400].decode(errors="replace")
            if e.code in (400, 401, 403, 422):
                return row["nama"], f"gagal HTTP {e.code}: {msg}"
            err = f"HTTP {e.code}: {msg}"
        except Exception as e:
            err = str(e)
        time.sleep(10 * (attempt + 1))
    return row["nama"], f"gagal: {err}"


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()), 1)
    except ValueError:
        return None


def catalog(rows):
    items, missing = [], []
    for r in rows:
        p = HERE / f"{r['nama']}.mp3"
        if not p.exists():
            missing.append(r["nama"])
            continue
        items.append({"file": p.name, "nama": r["nama"], "durasi": duration(p), "tempo": r["tempo"],
                      "cocok_buat": r["cocok"], "deskripsi": r["prompt"]})
    (HERE / "catalog.json").write_text(json.dumps(items, indent=1, ensure_ascii=False))
    lines = ["# Katalog Backsound", "",
             f"{len(items)} lagu instrumental, dibuat dengan ElevenLabs Music. Sumber prompt: `music_list.tsv`.",
             f"Semua dinormalisasi ke {TARGET_LUFS} LUFS: saat editing turunkan sekitar 12–18 dB di bawah suara orang.",
             "", "| File | Durasi | Tempo | Cocok buat | Deskripsi |", "|---|---|---|---|---|"]
    for it in items:
        lines.append(f"| `{it['file']}` | {it['durasi']} s | {it['tempo']} | {it['cocok_buat']} | {it['deskripsi']} |")
    (HERE / "KATALOG.md").write_text("\n".join(lines) + "\n")
    return items, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    rows = load_list()
    if not a.catalog:
        key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
        todo = [r for r in rows if not a.only or r["nama"] == a.only]
        with ThreadPoolExecutor(a.workers) as ex:
            for i, (name, status) in enumerate(ex.map(lambda r: generate(r, key), todo), 1):
                print(f"[{i:2d}/{len(todo)}] {name}: {status}", flush=True)
    items, missing = catalog(rows)
    print(json.dumps({"files": len(items), "missing": missing}, ensure_ascii=False))


if __name__ == "__main__":
    main()
