Make and schedule today's 3 TikTok posts. Do only these steps, then stop.

1. In the tiktok-media repo, run: python3 daily.py
   It needs PIXABAY_API_KEY (set in the environment), ffmpeg and Pillow. It makes 3 videos, force-pushes them to the `media` branch (expected: that branch only holds recent videos) and prints JSON with publish_at, video_url, caption and overlay for each post.
1b. NO PEOPLE: open each post's `frames` image (12 frames from the video) and look at it. If any frame shows a person or any body part, rerun daily.py with --attempts set for that slot (e.g. --attempts 0,1,0 re-picks post 2's background; use 2, 3... if needed) and check again. Only nature and city scenes with no people.
2. Call Metricool getScheduledPosts for today (blogId "8530910", timezone America/Phoenix). Skip any post already scheduled, and any post whose time has passed.
3. For each remaining post, call Metricool createScheduledPost with:
   - blogId: "8530910"
   - date: publish_at + "-07:00"
   - info: {"autoPublish": false, "draft": false, "descendants": [], "firstCommentText": "", "hasNotReadNotes": false, "media": [video_url], "mediaAltText": [], "providers": [{"network": "tiktok"}], "publicationDate": {"dateTime": publish_at, "timezone": "America/Phoenix"}, "shortener": false, "smartLinkData": {"ids": []}, "text": caption, "tiktokData": {"title": caption without the hashtags, "disableComment": false, "disableDuet": false, "disableStitch": false, "privacyOption": "PUBLIC_TO_EVERYONE", "commercialContentThirdParty": false, "commercialContentOwnBrand": false, "autoAddMusic": false, "isAigc": false}}
   autoPublish must stay false: the owner gets a phone notification at each time and adds a trending sound in TikTok before posting.
4. Don't commit anything to main. Reply with one short line per post (time + on-screen text), or exactly what failed.
