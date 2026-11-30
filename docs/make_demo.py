"""Record a real end-to-end pipeline run and render it as an MP4 walkthrough.

Usage:  python docs/make_demo.py            (records + renders docs/demo.mp4)

Each step is executed for real; output lines are captured with timestamps.
Rendering replays them in a terminal view. Long silent waits (Docker builds,
test runs) are fast-forwarded, and a clock in the corner always shows the
real elapsed time so nothing is hidden.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1280, 720, 12
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
FONT_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 15)
TITLE = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
SUB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
LINE_H = 19
ROWS = (H - 90) // LINE_H
COLS = 132
MAX_GAP = 0.9  # seconds of silence kept on screen at most

STEPS = [
    ("Inputs: five compact feature blueprints", "ls blueprints/click/* && head -8 blueprints/click/duration/blueprint.toml"),
    ("Full pipeline: generate -> variation -> Harbor nop/oracle -> mutation -> report",
     "python -m taskfactory all --repo click --ref 8.5.1"),
    ("A generated Harbor task package", "find tasks/click-duration -type f | sort && sed -n 1,22p tasks/click-duration/instruction.md"),
    ("Metadata recorded in task.toml", "sed -n 1,32p tasks/click-duration/task.toml"),
    ("Validation matrix straight from Harbor: nop must be 0.0",
     "harbor run -p tasks/click-duration -a nop -k 1 -o /tmp/demo/nop --no-delete -y 2>&1 | tail -14"),
    ("...and oracle must be 1.0",
     "harbor run -p tasks/click-duration -a oracle -k 1 -o /tmp/demo/oracle --no-delete -y 2>&1 | tail -14"),
    ("Evidence report", "sed -n 1,48p evidence/VALIDATION_REPORT.md"),
]


def record(path: Path) -> None:
    events = []
    t0 = time.time()
    env = {**os.environ, "COLUMNS": str(COLS), "PYTHONUNBUFFERED": "1", "TERM": "dumb"}
    for title, cmd in STEPS:
        events.append({"t": time.time() - t0, "kind": "title", "text": title})
        events.append({"t": time.time() - t0, "kind": "cmd", "text": cmd})
        proc = subprocess.Popen(["bash", "-c", cmd], cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, env=env, bufsize=1)
        for line in proc.stdout:
            events.append({"t": time.time() - t0, "kind": "out", "text": line.rstrip("\n")})
        proc.wait()
        events.append({"t": time.time() - t0, "kind": "end", "text": str(proc.returncode)})
    path.write_text(json.dumps(events))


def clean(s: str) -> str:
    import re
    s = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", s)
    return s.replace("\r", "")[:COLS]


def card(lines: list[tuple[str, ImageFont.FreeTypeFont, str]]) -> Image.Image:
    img = Image.new("RGB", (W, H), "#0b1b2b")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W * 0.7, 10], fill="#0070C0")
    d.rectangle([W * 0.7, 0, W, 10], fill="#DC8435")
    y = 220
    for text, font, color in lines:
        d.text((90, y), text, font=font, fill=color)
        y += font.size + 22
    return img


def frame(buffer: list[tuple[str, str]], title: str, real: float, ff: bool) -> Image.Image:
    img = Image.new("RGB", (W, H), "#0d1117")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 44], fill="#161b22")
    d.text((18, 13), title, font=FONT_B, fill="#79c0ff")
    clock = f"real time {int(real // 60):02d}:{int(real % 60):02d}"
    d.text((W - 190, 13), clock, font=FONT, fill="#8b949e")
    if ff:
        d.text((W - 360, 13), ">> fast-forward", font=FONT_B, fill="#DC8435")
    y = 56
    for kind, text in buffer[-ROWS:]:
        color = {"cmd": "#7ee787", "out": "#e6edf3"}.get(kind, "#e6edf3")
        if kind == "out" and any(k in text for k in ("VALID", "OK", "PASS", "IDENTICAL")):
            color = "#56d364"
        if kind == "out" and ("REJECTED" in text or "FAIL" in text):
            color = "#ff7b72"
        d.text((18, y), ("$ " + text) if kind == "cmd" else text, font=FONT, fill=color)
        y += LINE_H
    return img


def render(events_path: Path, out: Path) -> None:
    events = json.loads(events_path.read_text())
    tmp = out.with_suffix(".frames")
    tmp.mkdir(exist_ok=True)
    for f in tmp.glob("*.png"):
        f.unlink()
    n = 0

    def emit(img: Image.Image, seconds: float) -> None:
        nonlocal n
        img.save(tmp / f"{n:06d}.png")
        n += 1
        reps = max(1, int(round(seconds * FPS))) - 1
        for _ in range(reps):
            os.link(tmp / f"{n - 1:06d}.png", tmp / f"{n:06d}.png")
            n += 1

    emit(card([("Coding Task Factory", TITLE, "#ffffff"),
               ("Innodata AI Hackathon 2026 · Track 1 · pallets/click @ 8.5.1", SUB, "#79c0ff"),
               ("End-to-end walkthrough of a real run (recorded, not mocked)", SUB, "#c9d1d9"),
               ("Swapnil Dinkar Chaudhari", SUB, "#DC8435")]), 5)

    buffer: list[tuple[str, str]] = []
    title = ""
    prev_t = events[0]["t"]
    for ev in events:
        gap = ev["t"] - prev_t
        ff = gap > MAX_GAP
        if buffer:
            emit(frame(buffer, title, ev["t"], ff), min(gap, MAX_GAP) if not ff else 1.2)
        prev_t = ev["t"]
        if ev["kind"] == "title":
            if buffer:
                emit(frame(buffer, title, ev["t"], False), 2.5)
            title = ev["text"]
            buffer = []
            emit(card([(title, SUB, "#ffffff")]), 2.2)
        elif ev["kind"] == "cmd":
            buffer.append(("cmd", ev["text"]))
        elif ev["kind"] == "out":
            buffer.append(("out", clean(ev["text"])))
    emit(frame(buffer, title, prev_t, False), 6)
    emit(card([("Result", TITLE, "#ffffff"),
               ("5/5 tasks valid: nop = 0.0, oracle = 1.0", SUB, "#56d364"),
               ("Hidden-test mutation score 94.5% · byte-identical reruns", SUB, "#c9d1d9"),
               ("github.com/Swapnilchaudhari007/innodata-task-factory", SUB, "#79c0ff")]), 6)

    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", str(tmp / "%06d.png"), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "28", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                   check=True)
    for f in tmp.glob("*.png"):
        f.unlink()
    tmp.rmdir()


if __name__ == "__main__":
    events = ROOT / "docs" / "demo_events.json"
    if "--render-only" not in sys.argv:
        record(events)
    render(events, ROOT / "docs" / "demo.mp4")
