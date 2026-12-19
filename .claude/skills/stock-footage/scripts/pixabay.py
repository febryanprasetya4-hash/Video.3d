#!/usr/bin/env python3
"""Search and download free stock footage and photos from Pixabay (Pixabay Content License).

  python3 pixabay.py videos "ocean waves sunset" [--orientation vertical] [--min-duration 5] [-n 10]
  python3 pixabay.py images "coffee cup" [--orientation horizontal] [-n 10]
  python3 pixabay.py get video 12345 [--quality large] [--out assets/footage]
  python3 pixabay.py get image 67890 [--out assets/foto]

Search prints compact JSON (id, size, duration, tags, preview, page) to choose from.
`get` downloads the file and appends provenance (source page, author, licence, date) to
<out>/SUMBER.md and <out>/sources.json, so every asset can be traced back.

Needs PIXABAY_API_KEY in the environment (environment variable, not a network secret:
Pixabay takes the key as a URL parameter). Hosts: pixabay.com, cdn.pixabay.com.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API_IMG = "https://pixabay.com/api/"
API_VID = "https://pixabay.com/api/videos/"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) video-editing-assets/1.0", "Accept": "application/json"}
LICENCE = "Pixabay Content License (https://pixabay.com/service/license-summary/)"


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def key():
    k = os.environ.get("PIXABAY_API_KEY", "").strip()
    local = Path.home() / ".config" / "pixabay" / "key"
    if not k and local.exists():
        k = local.read_text().strip()
    if not k:
        die("PIXABAY_API_KEY is not set. Add it as an environment variable in the cloud "
            "environment settings (Video.3d -> Edit -> Environment variables) and start a new session.")
    return k


def call(url, params):
    params = dict(params, key=key())
    q = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{url}?{q}", headers=UA), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read()[:300].decode(errors="replace")
        if e.code in (400, 401, 403) and "key" in body.lower():
            die(f"Pixabay rejected the API key (HTTP {e.code}): {body}")
        die(f"Pixabay HTTP {e.code}: {body}")


def search(kind, a):
    common = {"q": a.query[:100], "per_page": max(3, min(a.n * 2, 200)), "safesearch": "true",
              "order": a.order, "lang": a.lang}
    if kind == "videos":
        d = call(API_VID, dict(common, video_type=a.type or "all"))
        out = []
        for h in d.get("hits", []):
            v = h["videos"]
            best = v.get("large") if v.get("large", {}).get("url") else v.get("medium")
            w, hh = best.get("width", 0), best.get("height", 0)
            orient = "vertical" if hh > w else "horizontal" if w > hh else "square"
            if a.orientation and a.orientation != orient:
                continue
            if h.get("duration", 0) < a.min_duration:
                continue
            out.append({"id": h["id"], "duration": h.get("duration"), "size": f"{w}x{hh}", "orientation": orient,
                        "qualities": [q for q in ("large", "medium", "small", "tiny") if v.get(q, {}).get("url")],
                        "tags": h.get("tags"), "user": h.get("user"),
                        "preview": v.get("tiny", {}).get("thumbnail") or v.get("small", {}).get("thumbnail"),
                        "page": h.get("pageURL")})
    else:
        d = call(API_IMG, dict(common, image_type=a.type or "photo",
                               orientation=a.orientation if a.orientation in ("horizontal", "vertical") else None))
        out = [{"id": h["id"], "size": f"{h.get('imageWidth')}x{h.get('imageHeight')}", "tags": h.get("tags"),
                "user": h.get("user"), "preview": h.get("webformatURL"), "page": h.get("pageURL")}
               for h in d.get("hits", [])]
    print(json.dumps({"total": d.get("totalHits"), "shown": len(out[:a.n]), "results": out[:a.n]},
                     indent=1, ensure_ascii=False))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "asset"


def record(outdir, entry):
    sj = outdir / "sources.json"
    data = json.loads(sj.read_text()) if sj.exists() else []
    data = [d for d in data if d["file"] != entry["file"]] + [entry]
    sj.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    lines = ["# Sumber aset", "", f"Semua file di folder ini dari Pixabay, lisensi: {LICENCE}.",
             "Boleh dipakai gratis termasuk komersial, tanpa wajib atribusi. Dilarang: menjual/membagikan ulang "
             "file mentahnya apa adanya, dan memakai orang/merek yang terlihat dengan cara menyesatkan.", "",
             "| File | Pixabay ID | Pembuat | Halaman sumber | Diunduh |", "|---|---|---|---|---|"]
    for d in data:
        lines.append(f"| `{d['file']}` | {d['id']} | {d['user']} | {d['page']} | {d['downloaded']} |")
    (outdir / "SUMBER.md").write_text("\n".join(lines) + "\n")


def get(kind, ident, a):
    outdir = Path(a.out or ("assets/footage" if kind == "video" else "assets/foto"))
    outdir.mkdir(parents=True, exist_ok=True)
    if kind == "video":
        d = call(API_VID, {"id": ident})
        if not d.get("hits"):
            die(f"video {ident} not found")
        h = d["hits"][0]
        v = h["videos"]
        order = [a.quality] + [q for q in ("large", "medium", "small", "tiny") if q != a.quality]
        q = next(q for q in order if v.get(q, {}).get("url"))
        url, ext = v[q]["url"], ".mp4"
        size = f"{v[q].get('width')}x{v[q].get('height')}"
    else:
        d = call(API_IMG, {"id": ident})
        if not d.get("hits"):
            die(f"image {ident} not found")
        h = d["hits"][0]
        url = h.get("largeImageURL") or h.get("webformatURL")
        ext = Path(urllib.parse.urlparse(url).path).suffix or ".jpg"
        size = f"{h.get('imageWidth')}x{h.get('imageHeight')}"
    name = a.name or f"{slug(h.get('tags', ''))}-{h['id']}"
    dest = outdir / f"{name}{ext}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        dest.write_bytes(r.read())
    entry = {"file": dest.name, "id": h["id"], "type": kind, "user": h.get("user"), "page": h.get("pageURL"),
             "tags": h.get("tags"), "size": size, "licence": LICENCE,
             "downloaded": dt.date.today().isoformat()}
    if kind == "video":
        entry["duration"] = h.get("duration")
    record(outdir, entry)
    print(json.dumps(dict(entry, path=str(dest)), indent=1, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for kind in ("videos", "images"):
        p = sub.add_parser(kind)
        p.add_argument("query")
        p.add_argument("-n", type=int, default=10)
        p.add_argument("--orientation", choices=["horizontal", "vertical", "square"])
        p.add_argument("--min-duration", type=float, default=0)
        p.add_argument("--type", help="videos: all|film|animation; images: photo|illustration|vector")
        p.add_argument("--order", choices=["popular", "latest"], default="popular")
        p.add_argument("--lang", default="en", help="query language, e.g. en, id")
        p.set_defaults(fn=lambda a, k=kind: search(k, a))
    p = sub.add_parser("get")
    p.add_argument("kind", choices=["video", "image"])
    p.add_argument("id")
    p.add_argument("--quality", choices=["large", "medium", "small", "tiny"], default="large")
    p.add_argument("--out")
    p.add_argument("--name", help="file name without extension")
    p.set_defaults(fn=lambda a: get(a.kind, a.id, a))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
