#!/usr/bin/env python3
"""Generate the SFX library in sfx_list.tsv with the ElevenLabs sound-generation API.

  python3 generate_sfx.py              # generate missing files, then rebuild the catalog
  python3 generate_sfx.py --catalog    # only rebuild catalog.json / KATALOG.md
  python3 generate_sfx.py --only ui    # one category

Needs an ElevenLabs API key: in this cloud environment the network proxy injects it;
elsewhere set ELEVENLABS_API_KEY. Existing files are skipped, so it is safe to re-run.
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
API = "https://api.elevenlabs.io/v1/sound-generation"
MODEL = "eleven_text_to_sound_v3"


def load_list():
    rows = []
    for line in (HERE / "sfx_list.tsv").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cat, name, dur, prompt = (line.split("\t") + ["", "", "", ""])[:4]
        rows.append({"kategori": cat, "nama": name, "durasi": float(dur) if dur else None, "prompt": prompt})
    return rows


def generate(row, key):
    out = HERE / row["kategori"] / f"{row['nama']}.mp3"
    if out.exists() and out.stat().st_size > 1000:
        return row["nama"], "ada"
    out.parent.mkdir(parents=True, exist_ok=True)
    body = {"text": row["prompt"], "model_id": MODEL}
    if row["durasi"]:
        body["duration_seconds"] = row["durasi"]
    for attempt in range(4):
        req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                     headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) < 1000:
                raise RuntimeError("empty audio")
            out.write_bytes(data)
            return row["nama"], "ok"
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode(errors="replace")
            if e.code in (401, 403, 422):
                return row["nama"], f"gagal HTTP {e.code}: {msg}"
            err = f"HTTP {e.code}: {msg}"
        except Exception as e:  # network hiccup
            err = str(e)
        time.sleep(3 * (attempt + 1))
    return row["nama"], f"gagal: {err}"


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()), 2)
    except ValueError:
        return None


def catalog(rows):
    items, missing = [], []
    for r in rows:
        p = HERE / r["kategori"] / f"{r['nama']}.mp3"
        if not p.exists():
            missing.append(r["nama"])
            continue
        items.append({"file": f"{r['kategori']}/{r['nama']}.mp3", "kategori": r["kategori"],
                      "nama": r["nama"], "durasi": duration(p), "deskripsi": r["prompt"]})
    (HERE / "catalog.json").write_text(json.dumps(items, indent=1, ensure_ascii=False))
    lines = ["# Katalog Sound Effect", "",
             f"{len(items)} file, dibuat dengan ElevenLabs ({MODEL}). Daftar sumber: `sfx_list.tsv`.", ""]
    cats = []
    for it in items:
        if it["kategori"] not in cats:
            cats.append(it["kategori"])
    for c in cats:
        lines += [f"## {c}", "", "| File | Durasi | Deskripsi |", "|---|---|---|"]
        for it in items:
            if it["kategori"] == c:
                lines.append(f"| `{it['file']}` | {it['durasi']} s | {it['deskripsi']} |")
        lines.append("")
    (HERE / "KATALOG.md").write_text("\n".join(lines))
    return items, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    rows = load_list()
    if not a.catalog:
        key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
        todo = [r for r in rows if not a.only or r["kategori"] == a.only]
        fails = []
        with ThreadPoolExecutor(a.workers) as ex:
            for i, (name, status) in enumerate(ex.map(lambda r: generate(r, key), todo), 1):
                print(f"[{i:3d}/{len(todo)}] {name}: {status}", flush=True)
                if status.startswith("gagal"):
                    fails.append(name)
        if fails:
            print(f"{len(fails)} gagal: {', '.join(fails)}", file=sys.stderr)
    items, missing = catalog(rows)
    print(json.dumps({"files": len(items), "missing": missing}, ensure_ascii=False))


if __name__ == "__main__":
    main()
