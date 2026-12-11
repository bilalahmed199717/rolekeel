"""Build the images in assets/. Needs Pillow (development only): pip install pillow

The terminal images and the GIF are drawings of text captured from a real `rolekeel demo` run: this script runs the
demo itself and renders what it printed. Nothing on them is typed by hand.
"""
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
NAVY, PANEL, LINE = (13, 21, 38), (22, 33, 56), (45, 61, 92)
WHITE, GREY, TEAL = (241, 245, 249), (148, 163, 184), (45, 212, 191)
GREEN, AMBER, RED = (74, 222, 128), (251, 191, 36), (248, 113, 113)
NAME, TAGLINE = "Rolekeel", "Your AI. Your Career. Your Control."


def font(names, size):
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def bold(size):
    return font(["segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"], size)


def regular(size):
    return font(["segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"], size)


def mono(size):
    return font(["consola.ttf", "DejaVuSansMono.ttf", "Menlo.ttc"], size)


def save(image, name):
    ASSETS.mkdir(exist_ok=True)
    clean = Image.new("RGB", image.size)
    clean.paste(image)  # a fresh image carries no metadata
    clean.save(ASSETS / name, optimize=True)


def mark(draw, x, y, size):
    """The logo: a rounded square with a check held by an open ring (the person who approves)."""
    draw.rounded_rectangle([x, y, x + size, y + size], radius=size // 4, fill=TEAL)
    inset, width = size * 0.18, max(2, size // 14)
    draw.arc([x + inset, y + inset, x + size - inset, y + size - inset], start=40, end=330, fill=NAVY, width=width)
    draw.line([(x + size * 0.34, y + size * 0.52), (x + size * 0.47, y + size * 0.65),
               (x + size * 0.76, y + size * 0.30)], fill=NAVY, width=width + 1, joint="curve")


def chips(draw, x, y, labels, size=26):
    face = regular(size)
    for label in labels:
        width = int(draw.textlength(label, font=face)) + size * 1.4
        draw.rounded_rectangle([x, y, x + width, y + size * 2], radius=size, outline=LINE, width=2, fill=PANEL)
        draw.text((x + size * 0.7, y + size * 0.38), label, font=face, fill=WHITE)
        x += width + 14


def hero(width, height, name, extra=None):
    image = Image.new("RGB", (width, height), NAVY)
    draw = ImageDraw.Draw(image)
    unit = height / 640 if height >= 600 else height / 420
    left = int(80 * unit)
    top = int((120 if height >= 600 else 55) * unit)
    size = int(112 * unit)
    mark(draw, left, top, size)
    draw.text((left + size + int(30 * unit), top - int(6 * unit)), NAME, font=bold(int(92 * unit)), fill=WHITE)
    draw.text((left, top + size + int(42 * unit)), TAGLINE, font=bold(int(44 * unit)), fill=TEAL)
    draw.text((left, top + size + int(112 * unit)),
              "A configurable, privacy-first employment toolkit. AI advice is optional.",
              font=regular(int(29 * unit)), fill=GREY)
    chips(draw, left, top + size + int(180 * unit), ["Fixed screening rules", "Local data", "You approve and submit"],
          int(24 * unit))
    if extra:
        draw.text((left, height - int(60 * unit)), extra, font=regular(int(24 * unit)), fill=GREY)
    save(image, name)


def wordmark():
    image = Image.new("RGB", (640, 180), NAVY)
    draw = ImageDraw.Draw(image)
    mark(draw, 40, 38, 104)
    draw.text((176, 34), NAME, font=bold(84), fill=WHITE)
    save(image, "logo.png")
    (ASSETS / "logo-mark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img" aria-label="Rolekeel">\n'
        '  <rect width="100" height="100" rx="25" fill="#2dd4bf"/>\n'
        '  <path d="M73 70.7A32 32 0 1 1 77.7 34" fill="none" stroke="#0d1526" stroke-width="7"/>\n'
        '  <path d="M34 52l13 13 29-35" fill="none" stroke="#0d1526" stroke-width="8" stroke-linejoin="round"/>\n'
        '</svg>\n', encoding="utf-8", newline="\n")


def box(draw, x, y, width, height, title, lines, colour=LINE):
    draw.rounded_rectangle([x, y, x + width, y + height], radius=16, fill=PANEL, outline=colour, width=3)
    draw.text((x + 20, y + 14), title, font=bold(25), fill=WHITE)
    for i, line in enumerate(lines):
        draw.text((x + 20, y + 56 + i * 30), line, font=regular(21), fill=GREY)


def arrow(draw, start, end, colour=TEAL):
    draw.line([start, end], fill=colour, width=4)
    (x1, y1), (x2, y2) = start, end
    if abs(x2 - x1) >= abs(y2 - y1):
        step = 14 if x2 > x1 else -14
        draw.polygon([(x2, y2), (x2 - step, y2 - 9), (x2 - step, y2 + 9)], fill=colour)
    else:
        step = 14 if y2 > y1 else -14
        draw.polygon([(x2, y2), (x2 - 9, y2 - step), (x2 + 9, y2 - step)], fill=colour)


def architecture():
    image = Image.new("RGB", (1400, 860), NAVY)
    draw = ImageDraw.Draw(image)
    draw.text((50, 30), "Architecture", font=bold(40), fill=WHITE)
    box(draw, 50, 110, 400, 150, "You", ["Approve, submit, record outcomes", "Own the data and the decisions"], TEAL)
    box(draw, 500, 110, 400, 150, "Coding agent (experimental)", ["Claude Code, Codex, Gemini CLI", "Follows AGENTS.md"])
    box(draw, 950, 110, 400, 150, "Model (optional)", ["Chat assistant by copy and paste,", "local model or compatible API"])
    box(draw, 50, 330, 850, 70, "rolekeel command line", [])
    arrow(draw, (250, 260), (250, 328))
    arrow(draw, (700, 260), (700, 328))
    box(draw, 950, 330, 400, 130, "ai/ (advice only)", ["Strict JSON in, no authority", "No name or contact in prompts"])
    arrow(draw, (1150, 260), (1150, 328))
    arrow(draw, (900, 365), (948, 365))
    cards = [("screening", ["BLOCKED / REVIEW", "/ ELIGIBLE"]), ("duplicates", ["URL, ID, employer,", "title, place"]),
             ("documents", ["contact data,", "placeholders, claims"]), ("approvals", ["digest-bound,", "one use"]),
             ("tracker", ["locked, atomic", "JSON writes"])]
    for i, (title, lines) in enumerate(cards):
        box(draw, 50 + i * 262, 500, 248, 140, title, lines)
    draw.text((50, 462), "Deterministic core: no model, no network", font=bold(23), fill=TEAL)
    arrow(draw, (475, 400), (475, 460))
    box(draw, 50, 700, 850, 120, "Your workspace, outside the repository",
        ["profile.toml · vacancies/ · documents/ · tracker.json · approvals.jsonl"], TEAL)
    arrow(draw, (475, 642), (475, 698))
    box(draw, 950, 700, 400, 120, "Public job boards", ["Greenhouse, Lever (read-only)"])
    arrow(draw, (948, 760), (902, 760))
    save(image, "architecture.png")


def demo_output():
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONUTF8": "1"}
    result = subprocess.run([sys.executable, "-m", "rolekeel", "demo"], capture_output=True, encoding="utf-8",
                            env=env, check=True)
    (ROOT / "examples").mkdir(exist_ok=True)
    (ROOT / "examples" / "demo-output.txt").write_text(result.stdout, encoding="utf-8", newline="\n")
    return result.stdout.rstrip("\n").split("\n")


def colour_of(line):
    text = line.strip()
    if text.startswith("["):
        return TEAL
    if text.startswith("BLOCKED") or text.startswith("Refused") or text.startswith("reply rejected"):
        return RED
    if text.startswith("REVIEW"):
        return AMBER
    if text.startswith("ELIGIBLE") or text.startswith("recorded"):
        return GREEN
    if text.startswith("why:"):
        return GREY
    return WHITE


def terminal(lines, title, rows=None):
    face, step, width = mono(19), 27, 1180
    rows = rows or len(lines)
    image = Image.new("RGB", (width, 66 + rows * step + 24), NAVY)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, 46], fill=PANEL)
    draw.text((22, 11), title, font=regular(18), fill=GREY)
    for i, line in enumerate(lines[-rows:]):
        draw.text((22, 64 + i * step), line, font=face, fill=colour_of(line))
    return image


def screenshots(lines):
    split = next(i for i, line in enumerate(lines) if line.startswith("[2]"))
    save(terminal(lines[:split - 1], "$ rolekeel demo   (1: screening, fictional data)"), "demo-screening.png")
    save(terminal(lines[split:], "$ rolekeel demo   (2: approval safeguards, fictional data)"), "demo-approval.png")


def animation(lines):
    rows, frames, durations, shown = 18, [], [], []
    blocks, block = [], []
    for line in lines:
        if not line and block:
            blocks.append(block + [""])
            block = []
        elif line:
            block.append(line)
    blocks.append(block)
    for block in blocks:
        shown += block
        frames.append(terminal(shown, "$ rolekeel demo   (recorded output, fictional data)", rows)
                      .quantize(colors=48, dither=Image.Dither.NONE))
        durations.append(min(6000, 900 + 260 * len(block)))
    durations[-1] = 7000
    frames[0].save(ASSETS / "demo.gif", save_all=True, append_images=frames[1:], duration=durations, loop=0,
                   optimize=True)


def main():
    ASSETS.mkdir(exist_ok=True)
    wordmark()
    hero(1280, 400, "banner.png")
    hero(1280, 640, "social-preview.png", "Free for your own career · Python · no runtime dependencies")
    hero(1200, 627, "linkedin-launch.png", "Free for your own career · try it with fictional data: rolekeel demo")
    architecture()
    lines = demo_output()
    screenshots(lines)
    animation(lines)
    for path in sorted(ASSETS.iterdir()):
        size = path.stat().st_size
        extra = f" {Image.open(path).size}" if path.suffix in (".png", ".gif") else ""
        print(f"{path.name:<24} {size / 1024:7.1f} KB{extra}")


if __name__ == "__main__":
    main()
