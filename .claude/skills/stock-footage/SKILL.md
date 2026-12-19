---
name: stock-footage
description: Find and download free-licence stock video footage (B-roll) and photos from Pixabay for video edits, with provenance recorded for every file. Use when an edit needs B-roll, cutaways, establishing shots, backgrounds, textures or photos the user doesn't have - "cari footage", "butuh b-roll", "stock video", "footage pantai/kota/kopi", "gambar gratis buat video".
---

# Stock footage from Pixabay

```bash
PX=.claude/skills/stock-footage/scripts/pixabay.py
python3 $PX videos "city night traffic" --orientation vertical --min-duration 8 -n 8
python3 $PX images "coffee beans" -n 8
python3 $PX get video 123456 --out assets/footage          # downloads + logs source
python3 $PX get image 654321 --out assets/foto
```

## Licence: what "free" means here
Everything on Pixabay is under the **Pixabay Content License**: free for commercial and non-commercial use, no attribution required, can be edited. **Not allowed:** selling or redistributing the files as-is (unmodified stock), using recognisable people in a way that misleads or offends, or implying endorsement by brands/trademarks that appear in the footage. So:
- Only take assets through this script (Pixabay API), never from other sites, so the licence is known.
- Avoid shots where a **brand logo or recognisable face** is the subject in an ad/promo context; prefer hands, silhouettes, crowds, landscapes, objects.
- Every `get` writes `SUMBER.md` + `sources.json` in the output folder (ID, author, page URL, date). Keep them with the project; credit the author in the description when convenient (nice, not required).

## Choosing footage
1. Search in **English** (best results; `--lang id` works but finds less). Use concrete nouns + setting + light: "rain window night", "hands typing laptop close up", "aerial rice field indonesia".
2. Filter for the edit: `--orientation vertical` for Shorts/Reels/TikTok (fewer results; horizontal footage can be reframed with video-clipper `--fit crop/blur` or face-reframe), `--min-duration` ≥ the slot length plus 2 s.
3. **Look before downloading**: open the `preview` thumbnails (download them to scratch and view) and pick by content, framing and motion. Tags alone are unreliable.
4. Download `large` (1920px+) for final renders; `medium` for drafts or vertical crops of small areas.
5. Put downloads in the project's `assets/footage/` (video) or `assets/foto/` (images). Large videos: don't commit to git unless the user wants them in the repo; deliver or keep locally instead.

## Use in edits
- B-roll over talking: cut the speaker's audio continuous, lay footage on top for 2–4 s per shot.
- Beat-synced reels: footage → `scene-and-beat montage` with music from `assets/musik/`.
- Match look: grade footage with media-use LUTs so stock and own footage feel the same.

## Setup
`PIXABAY_API_KEY` must be set as an **environment variable** in the cloud environment (Pixabay takes the key as a URL parameter, so a header-injected network secret doesn't work). Hosts `pixabay.com` and `cdn.pixabay.com` must be allowed. As a session-only fallback the script also reads `~/.config/pixabay/key` (outside the repo; never commit a key). Without either it stops with instructions. Requests send a browser-style User-Agent: Pixabay's Cloudflare returns `error code: 1010` to Python's default one. API limit: 100 requests/minute; cache results instead of re-searching.
