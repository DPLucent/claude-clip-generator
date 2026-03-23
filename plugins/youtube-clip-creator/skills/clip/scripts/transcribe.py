"""Transcribe a video file using OpenAI Whisper API."""

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from openai import OpenAI

MAX_CHUNK_BYTES = 20 * 1024 * 1024  # Whisper limit is 25 MB; we target 20 MB


def _duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def _extract_audio(source, output, start=None, dur=None):
    cmd = ["ffmpeg", "-y", "-i", str(source)]
    if start is not None:
        cmd += ["-ss", str(start)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-vn", "-acodec", "libmp3lame", "-b:a", "128k", str(output)]
    subprocess.run(cmd, capture_output=True, check=True)


def _transcribe_chunk(client, audio_path, offset=0.0):
    resp = client.audio.transcriptions.create(
        file=audio_path,
        model="whisper-1",
        response_format="verbose_json",
        timestamp_granularities=["word", "segment"],
    )
    segments = [
        {"text": s.text.strip(), "start": round(s.start + offset, 2), "end": round(s.end + offset, 2)}
        for s in (resp.segments or [])
    ]
    words = [
        {"word": w.word.strip(), "start": round(w.start + offset, 2), "end": round(w.end + offset, 2)}
        for w in (resp.words or [])
    ]
    return {"text": resp.text, "segments": segments, "words": words, "language": resp.language or ""}


def main():
    source = Path(sys.argv[1])
    if not source.exists():
        print(f"ERROR: File not found: {source}", file=sys.stderr)
        sys.exit(1)

    client = OpenAI()
    total_dur = _duration(source)

    audio = Path(tempfile.mktemp(suffix=".mp3"))
    _extract_audio(source, audio)

    try:
        size = audio.stat().st_size
        if size <= MAX_CHUNK_BYTES:
            result = _transcribe_chunk(client, audio)
        else:
            chunk_dur = (MAX_CHUNK_BYTES * 8) / 128_000
            n = math.ceil(total_dur / chunk_dur)
            all_seg, all_word, all_txt, lang = [], [], [], ""
            for i in range(n):
                s = i * chunk_dur
                d = min(chunk_dur, total_dur - s)
                chunk = Path(tempfile.mktemp(suffix=".mp3"))
                try:
                    _extract_audio(audio, chunk, start=s, dur=d)
                    r = _transcribe_chunk(client, chunk, offset=s)
                    all_seg.extend(r["segments"])
                    all_word.extend(r["words"])
                    all_txt.append(r["text"])
                    if not lang:
                        lang = r["language"]
                finally:
                    chunk.unlink(missing_ok=True)
            result = {"text": " ".join(all_txt), "segments": all_seg, "words": all_word, "language": lang}
    finally:
        audio.unlink(missing_ok=True)

    result["duration"] = total_dur
    result["source_path"] = str(source)

    out = source.with_name(source.stem + "_transcript.json")
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps({"transcript_path": str(out), "duration": total_dur}))


if __name__ == "__main__":
    main()
