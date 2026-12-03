# tiktok-media

Daily follow-for-follow TikTok posts: a Pixabay nature/city background with text on screen.

- `make_post.py` makes one 1080x1920, 9-second video. Needs `PIXABAY_API_KEY`, ffmpeg and Pillow.
- `daily.py` makes the day's 3 posts (11 AM, 3 PM, 6 PM Arizona time), uploads the videos to the
  `media` branch (rebuilt each run, keeping only today's and yesterday's videos) and prints each
  post's public video URL and caption for scheduling in Metricool.
- `texts.json` holds the on-screen texts, captions, hashtags and Pixabay search words. Edit it freely.

Posts are scheduled in Metricool with auto-publish off, so the phone app sends a notification at
each time and you add a trending sound in TikTok before posting.
