"""Render the seven narrated films with the pinned Manim engine, macOS say and FFmpeg."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

COURSE = Path(__file__).resolve().parents[1]
ASSETS = COURSE / "assets"
STORY = json.loads((COURSE / "tools/story.json").read_text())
FPS = 20


def run(*args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)


def duration(audio):
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(audio),
            ],
            text=True,
        ).strip()
    )


def render(slug, scratch):
    chunks, captions = [], []
    start = 0.0
    for i, (title, narration) in enumerate(STORY[slug]):
        aiff = scratch / f"part{i}.aiff"
        wave = scratch / f"part{i}.wav"
        run("say", "-v", "Samantha", "-r", "171", "-o", aiff, narration)
        # Snap section boundaries to frames, leaving a brief pause for the visual.
        seconds = (round((duration(aiff) + 0.65) * FPS)) / FPS
        run(
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            aiff,
            "-af",
            "apad",
            "-t",
            seconds,
            "-ar",
            "44100",
            "-ac",
            "1",
            wave,
        )
        chunks.append(seconds)
        captions.append(
            dict(
                start=round(start, 2),
                end=round(start + seconds, 2),
                title=title,
                text=narration,
            )
        )
        start += seconds
    (scratch / "audio.txt").write_text(
        "".join(f"file 'part{i}.wav'\n" for i in range(len(chunks)))
    )
    run(
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        scratch / "audio.txt",
        "-c:a",
        "aac",
        "-b:a",
        "100k",
        scratch / "audio.m4a",
    )
    manim = Path(sys.executable).parent / "manimgl"
    run(
        manim,
        COURSE / "tools/scenes.py",
        "Chapter",
        "-w",
        "-r",
        "1024x576",
        "--fps",
        FPS,
        "-c",
        "#142C2D",
        "--video_dir",
        scratch,
        cwd=scratch,
        env={
            **os.environ,
            "LESSON_SLUG": slug,
            "LESSON_SECONDS": json.dumps(chunks),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    run(
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        scratch / "Chapter.mp4",
        "-i",
        scratch / "audio.m4a",
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        ASSETS / f"{slug}.mp4",
    )
    poster_time = (
        sum(chunks[:2]) + chunks[2] * 0.75
        if slug == "terminal"
        else chunks[0] + chunks[1] * 0.75
    )
    run(
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        poster_time,
        "-i",
        ASSETS / f"{slug}.mp4",
        "-frames:v",
        "1",
        "-q:v",
        "3",
        ASSETS / f"{slug}.jpg",
    )
    return captions


if __name__ == "__main__":
    cues = {}
    for slug in STORY:
        with tempfile.TemporaryDirectory(prefix=f"course-{slug}-") as td:
            cues[slug] = render(slug, Path(td))
    (ASSETS / "media.js").write_text(
        "window.COURSE_MEDIA = " + json.dumps(cues) + ";\n"
    )
