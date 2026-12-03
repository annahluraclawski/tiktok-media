#!/usr/bin/env python3
"""Make one vertical TikTok post: a Pixabay nature/city background with text on screen.

Usage:
  python3 make_post.py --slot 0            # needs PIXABAY_API_KEY in the environment
  python3 make_post.py --bg some_video.mp4  # test with a local background

Writes <out>/post_<date>_<slot>.mp4 and a matching .json with the TikTok caption.
The text and background are chosen from the date and slot, so each post of the day
is different and the list cycles without needing to remember what was used.
"""
import argparse
import datetime as dt
import json
import os
import random
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
W, H = 1080, 1920
DURATION = 9  # seconds
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def pick(seq, n):
    return seq[n % len(seq)]


def has_people(hit, people_words):
    tags = {t.strip().lower() for t in hit.get("tags", "").split(",")}
    words = {w for t in tags for w in t.split()}
    return any(p in tags or p in words for p in people_words)


def pixabay_video(query, rng, workdir, people_words):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        sys.exit("PIXABAY_API_KEY is not set. Add your free Pixabay API key to the environment.")
    params = urllib.parse.urlencode({
        "key": key, "q": query, "video_type": "film", "safesearch": "true",
        "per_page": 50, "min_width": 1280,
    })
    api = urllib.request.Request(f"https://pixabay.com/api/videos/?{params}",
                                 headers={"User-Agent": "Mozilla/5.0"})  # Cloudflare blocks Python's default UA
    with urllib.request.urlopen(api, timeout=30) as r:
        hits = json.load(r).get("hits", [])
    hits = [h for h in hits if h.get("duration", 0) >= DURATION and not has_people(h, people_words)]
    if not hits:
        raise RuntimeError(f"no Pixabay videos for {query!r}")
    hit = rng.choice(hits)
    videos = hit["videos"]
    src = next(videos[s] for s in ("large", "medium", "small") if videos.get(s, {}).get("url"))
    path = Path(workdir) / f"pixabay_{hit['id']}.mp4"
    req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        f.write(r.read())
    return path, hit


def text_overlay(text, path):
    """Big white text with a black outline, centered, on a transparent 1080x1920 image."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    size, maxw = 88, W - 160
    font = ImageFont.truetype(FONT, size)
    lines = []
    for para in text.upper().split("\n"):  # wrap each line so the text can stay big
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if cur and d.textlength(trial, font=font) > maxw:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        lines.append(cur)
    stroke = max(4, size // 12)
    gap = int(size * 0.3)
    heights = [d.textbbox((0, 0), l, font=font, stroke_width=stroke)[3] for l in lines]
    y = (H - sum(heights) - gap * (len(lines) - 1)) // 2 - 80
    for line, lh in zip(lines, heights):
        x = (W - d.textlength(line, font=font)) // 2
        d.text((x, y), line, font=font, fill="white", stroke_width=stroke, stroke_fill="black")
        y += lh + gap
    img.save(path)


def render(bg, overlay_png, out):
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(bg)
    ]).decode().strip() or 0)
    loop = ["-stream_loop", "-1"] if dur < DURATION else []
    start = ["-ss", f"{max(0.0, (dur - DURATION) / 3):.2f}"] if dur > DURATION + 1 else []
    vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"eq=brightness=-0.06,setsar=1,fps=30[bg];[bg][1:v]overlay=0:0,format=yuv420p[v]")
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", *loop, *start, "-i", str(bg), "-i", str(overlay_png),
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-filter_complex", vf, "-map", "[v]", "-map", "2:a", "-t", str(DURATION),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(out),
    ], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", type=int, default=0, help="0, 1 or 2: which post of the day")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--attempt", type=int, default=0,
                    help="pick a different background (use if the first one shows people)")
    ap.add_argument("--bg", help="use this local video instead of downloading from Pixabay")
    ap.add_argument("--out", default=str(HERE / "output"))
    a = ap.parse_args()

    cfg = json.loads((HERE / "texts.json").read_text())
    day = dt.date.fromisoformat(a.date).toordinal()
    n = day * 3 + a.slot
    rng = random.Random(n * 100 + a.attempt)
    overlay_text = pick(cfg["overlays"], n * 7)  # stride 7 so neighbouring posts differ
    caption = f'{pick(cfg["captions"], n * 3)} {pick(cfg["hashtag_sets"], n)}'
    query = pick(cfg["queries"], n * 3 + a.attempt)

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"post_{a.date}_{a.slot}"
    with tempfile.TemporaryDirectory() as tmp:
        if a.bg:
            bg, source = Path(a.bg), {"local": a.bg}
        else:
            bg, hit = pixabay_video(query, rng, tmp, cfg["people_words"])
            source = {"pixabay_id": hit["id"], "page": hit.get("pageURL"), "query": query}
        png = Path(tmp) / "text.png"
        text_overlay(overlay_text, png)
        render(bg, png, out_dir / f"{stem}.mp4")

    meta = {"video": str(out_dir / f"{stem}.mp4"), "caption": caption,
            "overlay": overlay_text, "source": source, "date": a.date, "slot": a.slot}
    # 12-frame contact sheet so a person (or Claude) can check for people before posting
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out_dir / f"{stem}.mp4"), "-vf",
                    "fps=12/9,scale=270:-1,tile=6x2", "-frames:v", "1",
                    str(out_dir / f"{stem}_frames.jpg")], check=True)
    meta["frames"] = str(out_dir / f"{stem}_frames.jpg")
    (out_dir / f"{stem}.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
