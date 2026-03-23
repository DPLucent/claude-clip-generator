"""Render a clip: extract segment, crop to 9:16, add hook overlay text, write .mp4."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = str(
    Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Montserrat-Bold.ttf"
)
TARGET_W, TARGET_H = 1080, 1920
FONT_SIZE = 55
STROKE_W = 3
LINE_SPACING = 10


def _render_text_png(text: str) -> Path:
    """Render multi-line hook text onto a transparent PNG."""
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    lines = text.replace("\\n", "\n").split("\n")

    tmp_measure = Image.new("RGBA", (4000, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp_measure)
    sizes = []
    for line in lines:
        bb = draw.textbbox((0, 0), line, font=font, stroke_width=STROKE_W)
        sizes.append((bb[2] - bb[0], bb[3] - bb[1]))

    max_w = max(w for w, _ in sizes)
    total_h = sum(h for _, h in sizes) + LINE_SPACING * (len(lines) - 1)
    pad = STROKE_W + 4

    img = Image.new("RGBA", (max_w + pad * 2, total_h + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    y = pad
    for line, (lw, lh) in zip(lines, sizes):
        x = pad + (max_w - lw) // 2
        draw.text(
            (x, y), line, font=font,
            fill="white", stroke_width=STROKE_W, stroke_fill="black",
        )
        y += lh + LINE_SPACING

    out = Path(tempfile.mktemp(suffix=".png"))
    img.save(str(out))
    return out


def main():
    source = sys.argv[1]
    start = float(sys.argv[2])
    end = float(sys.argv[3])
    hook_text = sys.argv[4] if len(sys.argv) > 4 else ""
    output = sys.argv[5] if len(sys.argv) > 5 else "output/clip.mp4"

    Path(output).parent.mkdir(parents=True, exist_ok=True)

    crop_scale = (
        f"crop='if(gt(iw/ih,9/16),ih*9/16,iw)':'if(gt(iw/ih,9/16),ih,iw*16/9)',"
        f"scale={TARGET_W}:{TARGET_H}:flags=lanczos"
    )

    text_png = None
    if hook_text:
        text_png = _render_text_png(hook_text)
        overlay_y = int(TARGET_H * 0.12)
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(start), "-to", str(end), "-i", source,
            "-i", str(text_png),
            "-filter_complex",
            f"[0:v]{crop_scale}[v];[v][1:v]overlay=(W-w)/2:{overlay_y}:enable='lt(t\\,4)'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            output,
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(start), "-to", str(end), "-i", source,
            "-vf", crop_scale,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            output,
        ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if text_png:
        text_png.unlink(missing_ok=True)

    if result.returncode != 0:
        print(f"ffmpeg error:\n{result.stderr[-2000:]}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps({"output_path": output}))


if __name__ == "__main__":
    main()
