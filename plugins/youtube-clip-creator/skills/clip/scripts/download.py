"""Download a YouTube video using yt-dlp."""

import json
import re
import sys
from pathlib import Path


def _slug(title: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", title).strip("_").lower()[:120]


def main():
    url = sys.argv[1]
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)

    import yt_dlp

    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
        info = ydl.extract_info(url, download=False)
        if info is None:
            print("ERROR: Could not extract video info.", file=sys.stderr)
            sys.exit(1)

    title = info.get("title", "untitled")
    duration = float(info.get("duration", 0))
    slug = _slug(title)

    with yt_dlp.YoutubeDL(
        {
            "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
            "merge_output_format": "mp4",
            "outtmpl": str(out_dir / f"{slug}.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
        }
    ) as ydl:
        ydl.download([url])

    path = out_dir / f"{slug}.mp4"
    if not path.exists():
        candidates = list(out_dir.glob(f"{slug}.*"))
        path = candidates[0] if candidates else path

    print(json.dumps({"path": str(path), "title": title, "duration": duration}))


if __name__ == "__main__":
    main()
