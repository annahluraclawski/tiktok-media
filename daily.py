#!/usr/bin/env python3
"""Make the day's 3 TikTok posts and publish the videos to the public tiktok-media repo.

Usage: python3 daily.py [--date YYYY-MM-DD]

The videos go on the `media` branch of annahluraclawski/tiktok-media, which is
rebuilt as a single commit each run holding only today's and yesterday's videos,
so the repo never grows. Prints JSON with each post's public video URL, caption
and Arizona posting time, ready to schedule in Metricool.
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
TZ = "America/Phoenix"
TIMES = ["11:00:00", "15:00:00", "18:00:00"]
OWNER_REPO = "annahluraclawski/tiktok-media"
BRANCH = "media"


def git(repo, *args, check=True):
    return subprocess.run(["git", "-C", str(repo), *args], check=check,
                          capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.datetime.now(ZoneInfo(TZ)).date().isoformat())
    ap.add_argument("--attempts", default="0,0,0",
                    help="per-slot background attempt numbers, e.g. 0,1,0 to re-pick slot 1's video")
    a = ap.parse_args()
    attempts = [int(x) for x in a.attempts.split(",")]

    out = HERE / "output"
    posts = []
    for slot, t in enumerate(TIMES):
        subprocess.run([sys.executable, str(HERE / "make_post.py"), "--slot", str(slot),
                        "--date", a.date, "--out", str(out),
                        "--attempt", str(attempts[slot])], check=True, stdout=subprocess.DEVNULL)
        meta = json.loads((out / f"post_{a.date}_{slot}.json").read_text())
        meta["publish_at"] = f"{a.date}T{t}"
        posts.append(meta)

    # Rebuild the media branch in a separate temporary clone (so the code checkout is
    # never touched): yesterday's videos (if any) + today's, as one commit.
    yesterday = (dt.date.fromisoformat(a.date) - dt.timedelta(days=1)).isoformat()
    repo = Path(tempfile.mkdtemp(prefix="tiktok-media-"))
    keep = {}
    if subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", BRANCH,
                       f"https://github.com/{OWNER_REPO}", str(repo)]).returncode == 0:
        for f in repo.glob(f"post_{yesterday}_*.mp4"):
            keep[f.name] = f.read_bytes()
        git(repo, "checkout", "-q", "--orphan", f"{BRANCH}-new")
        git(repo, "rm", "-rqf", "--ignore-unmatch", ".")
    else:  # first run: no media branch yet
        shutil.rmtree(repo)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        git(repo, "remote", "add", "origin", f"https://github.com/{OWNER_REPO}")
    for name, data in keep.items():
        (repo / name).write_bytes(data)
    for p in posts:
        shutil.copy(p["video"], repo / Path(p["video"]).name)
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=TikTok poster", "-c", "user.email=noreply@anthropic.com",
        "commit", "-qm", f"Videos for {a.date}")
    push = git(repo, "push", "-f", "origin", f"HEAD:refs/heads/{BRANCH}", check=False)
    if push.returncode != 0:
        sys.exit(f"push failed:\n{push.stderr}")

    for p in posts:
        name = Path(p["video"]).name
        p["video_url"] = f"https://raw.githubusercontent.com/{OWNER_REPO}/{BRANCH}/{name}"
    print(json.dumps({"timezone": TZ, "posts": [
        {k: p[k] for k in ("publish_at", "video_url", "caption", "overlay", "frames")} for p in posts
    ]}, indent=2))


if __name__ == "__main__":
    main()
