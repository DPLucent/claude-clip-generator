---
name: youtube-clip-creator
# prettier-ignore
description: Creates 5 short-form vertical video clips (TikTok/Reels/Shorts) from a YouTube URL with hook overlays, burned-in word-level captions with active-word highlighting, and social media captions. Use when user provides a YouTube URL and asks to "create clips", "make shorts", "clip this video", "extract highlights", or "turn this into TikTok clips".
# prettier-ignore
compatibility: Requires Python 3.10+, ffmpeg, and an OPENAI_API_KEY environment variable. Designed for Claude Code on macOS/Linux.
metadata:
  author: Raylight
  version: 1.0.0
---

# YouTube Clip Creator

Turn any YouTube video into 5 short-form vertical clips with hook overlays, burned-in word-level captions, and social media captions.

## Prerequisites

Before starting, verify the user's environment:

1. **Python 3.10+** — run `python3 --version`
2. **ffmpeg** — run `ffmpeg -version`
3. **OPENAI_API_KEY** — run `echo $OPENAI_API_KEY` (must be set for Whisper transcription)

If any are missing, help the user install them before proceeding.

## Setup

Install Python dependencies (only needed once):

```bash
pip install -r scripts/requirements.txt
```

## Workflow

### Step 1: Download the video

```bash
python scripts/download.py "<YOUTUBE_URL>" output/
```

This downloads the video at up to 1080p and saves it to `output/`. The script prints JSON with the file path, title, and duration.

### Step 2: Transcribe

```bash
python scripts/transcribe.py output/<video_file>.mp4
```

This extracts audio, sends it to OpenAI Whisper, and saves a transcript JSON file next to the video. The script prints JSON with the transcript path and total duration.

For long videos (over ~20 minutes), the audio is automatically chunked to stay within Whisper's size limits.

### Step 3: Identify the 5 best clips

Read the transcript JSON file. Focus on the `segments` array — each segment has `text`, `start`, and `end` fields.

Format the transcript as timestamped lines:

```
[start-end] text
```

Then consult `references/clip-identification.md` for the full criteria and identify exactly 5 clip-worthy moments. For each clip, determine:

- **start_time** and **end_time** (must match segment timestamps)
- **title** — short descriptive name
- **hook** — a scroll-stopping opening sentence
- **body** — 1-3 sentence summary of the clip's content
- **reason** — why this moment works as short-form content
- **score** — 1-10 quality rating

Each clip should be 30-90 seconds long. Rank by score, best first.

CRITICAL: Use ONLY timestamps from the transcript. Do not invent timestamps.

### Step 4: Generate hook overlays and captions

For each of the 5 clips, consult `references/hook-frameworks.md` and `references/overlay-and-caption.md` to generate:

- **hook_overlay** — 4-15 word on-screen text, split across 1-3 lines with `\n`. Serious, provocative, no emojis. Must complement (not repeat) the spoken hook.
- **caption** — One punchy sentence + exactly 5 hashtags (always include #fyp). No emojis, no em dashes.

### Step 5: Render each clip

For each of the 5 clips, run:

```bash
python scripts/render.py output/<video_file>.mp4 <start_time> <end_time> "<hook_overlay>" output/clip_<N>.mp4
```

This extracts the segment, center-crops to 9:16 vertical (1080x1920), adds the hook overlay as white text with black stroke for the first 4 seconds, and writes the final .mp4.

If the hook_overlay contains `\n` for line breaks, pass it as-is — the script handles multi-line rendering.

### Step 6: Burn captions into each clip

For each of the 5 clips, burn word-level captions with active-word highlighting:

```bash
python scripts/burn_captions.py output/clip_<N>.mp4 output/<video_file>_transcript.json <start_time> <end_time> output/clip_<N>.mp4
```

This reads the transcript's word-level timestamps, extracts the words for this clip's time range, groups them into chunks of 3, and composites them onto the video at 62% from the top. The currently-spoken word is highlighted in gold at a slightly larger size, while the other words in the group are white.

The script supports overwriting the input file (it uses a temp file internally).

### Step 7: Save captions

Write each social media caption to a text file:

```
output/caption_1.txt
output/caption_2.txt
...
output/caption_5.txt
```

### Step 8: Present results

Show the user a summary table:

| # | Title | Duration | Score | Hook Overlay | Caption Preview |
|---|-------|----------|-------|--------------|-----------------|

Then confirm all 5 clips and captions are in the `output/` folder.

## Troubleshooting

### ffmpeg not found
Install via: `brew install ffmpeg` (macOS) or `sudo apt install ffmpeg` (Linux).

### OPENAI_API_KEY not set
```bash
export OPENAI_API_KEY="sk-..."
```

### yt-dlp download fails
Try updating: `pip install --upgrade yt-dlp`. Some videos may be geo-restricted or private.

### Whisper transcription empty
The video may have no spoken audio. Check by playing the video. Very short videos (under 10 seconds) may also fail.

### ffmpeg render fails
Check that the source video file exists and is a valid .mp4. The error output from ffmpeg will indicate the specific issue.
