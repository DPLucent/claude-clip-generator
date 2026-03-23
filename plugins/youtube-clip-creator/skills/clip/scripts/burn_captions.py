"""Burn word-level captions with active-word highlighting into a rendered clip.

Takes a rendered clip .mp4 and the full transcript JSON, extracts the words
that fall within the clip's time range, groups them into chunks of 3, and
composites timed caption overlays with the active word highlighted in gold.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from moviepy import CompositeVideoClip, ImageClip, VideoFileClip
from PIL import Image, ImageDraw, ImageFont

FONT_PATH = str(
    Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Montserrat-Bold.ttf"
)
FONT_SIZE = 80
ACTIVE_FONT_SIZE = 96
COLOR = "white"
ACTIVE_COLOR = "#FFD700"
STROKE_COLOR = "black"
STROKE_W = 4
POSITION_Y = 0.62
WORDS_PER_GROUP = 3


def _group_words(words, n=3):
    groups = []
    for i in range(0, len(words), n):
        chunk = words[i : i + n]
        groups.append(chunk)
    return groups


def _render_state(group, active_idx, font, active_font):
    """Render one caption frame: all words white, active word gold + bigger."""
    pad = STROKE_W * 2 + 10
    word_texts = [w["word"] for w in group]

    tmp = Image.new("RGBA", (4000, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp)

    sizes = []
    for j, wt in enumerate(word_texts):
        f = active_font if j == active_idx else font
        bb = draw.textbbox((0, 0), wt, font=f, stroke_width=STROKE_W)
        sizes.append((bb[2] - bb[0], bb[3] - bb[1]))

    space_bb = draw.textbbox((0, 0), " ", font=font, stroke_width=STROKE_W)
    space_w = max(space_bb[2] - space_bb[0], 10)

    total_w = sum(w for w, _ in sizes) + space_w * (len(word_texts) - 1)
    max_h = max(h for _, h in sizes)

    img_w = total_w + pad * 2
    img_h = max_h + pad * 2
    if img_w % 2:
        img_w += 1
    if img_h % 2:
        img_h += 1
    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x = pad
    for j, (wt, (ww, wh)) in enumerate(zip(word_texts, sizes)):
        f = active_font if j == active_idx else font
        fill = ACTIVE_COLOR if j == active_idx else COLOR
        y = pad + (max_h - wh)
        draw.text(
            (x, y), wt, font=f,
            fill=fill, stroke_width=STROKE_W, stroke_fill=STROKE_COLOR,
        )
        x += ww + space_w

    return np.array(img)


def main():
    clip_path = sys.argv[1]
    transcript_path = sys.argv[2]
    start_time = float(sys.argv[3])
    end_time = float(sys.argv[4])
    output_path = sys.argv[5]

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    transcript = json.loads(Path(transcript_path).read_text())
    words = [
        {"word": w["word"], "start": w["start"] - start_time, "end": w["end"] - start_time}
        for w in transcript.get("words", [])
        if w["start"] >= start_time - 0.05 and w["end"] <= end_time + 0.05
    ]

    if not words:
        shutil.copy2(clip_path, output_path)
        print(json.dumps({"output_path": output_path, "captions_burned": False}))
        return

    groups = _group_words(words, WORDS_PER_GROUP)

    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    active_font = ImageFont.truetype(FONT_PATH, ACTIVE_FONT_SIZE)

    caption_clips = []
    for group in groups:
        for wi, word in enumerate(group):
            t_start = word["start"]
            t_end = group[wi + 1]["start"] if wi + 1 < len(group) else word["end"]
            if t_end <= t_start:
                continue

            img_arr = _render_state(group, wi, font, active_font)
            c = (
                ImageClip(img_arr)
                .with_start(t_start)
                .with_end(t_end)
                .with_position(("center", POSITION_Y), relative=True)
            )
            caption_clips.append(c)

    # Write to temp if overwriting the input
    write_path = output_path
    if Path(clip_path).resolve() == Path(output_path).resolve():
        write_path = tempfile.mktemp(suffix=".mp4")

    video = VideoFileClip(clip_path)
    try:
        final = CompositeVideoClip([video, *caption_clips])
        final.write_videofile(write_path, logger=None, codec="libx264", audio_codec="aac")
        final.close()
    finally:
        video.close()

    if write_path != output_path:
        Path(write_path).replace(output_path)

    print(json.dumps({"output_path": output_path, "captions_burned": True}))


if __name__ == "__main__":
    main()
