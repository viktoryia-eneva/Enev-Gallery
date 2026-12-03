"""Make frontend/public/og-default.jpg: the 1200x630 picture Facebook shows
for the map's own link (an album link shows its cover instead).

Usage (from the repo root): backend\\.venv\\Scripts\\python tools\\make_og_default.py
Needs the Georgia font that comes with Windows.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "backend" / "assets" / "logo.png"
TARGET = ROOT / "frontend" / "public" / "og-default.jpg"
FONTS = Path("C:/Windows/Fonts")

TEAL, DEEP, GOLD, CREAM = (14, 79, 92), (8, 52, 61), (228, 163, 102), (255, 245, 232)

image = Image.new("RGB", (1200, 630), DEEP)
draw = ImageDraw.Draw(image)
# A soft lighter circle behind the logo
for r, colour in ((330, TEAL), (250, (18, 92, 106))):
    draw.ellipse((300 - r, 315 - r, 300 + r, 315 + r), fill=colour)

logo = Image.open(LOGO).convert("RGBA").resize((380, 380), Image.Resampling.LANCZOS)
image.paste(logo, (110, 125), logo)

title = ImageFont.truetype(str(FONTS / "georgiab.ttf"), 84)
line = ImageFont.truetype(str(FONTS / "georgia.ttf"), 34)
small = ImageFont.truetype(str(FONTS / "arialbd.ttf"), 24)
draw.text((560, 200), "Спомени", font=title, fill=CREAM)
draw.text((560, 290), "от пътя", font=title, fill=CREAM)
draw.line((562, 405, 760, 405), fill=GOLD, width=3)
draw.text((560, 430), "Снимки от всички наши екскурзии", font=line, fill=GOLD)
draw.text((560, 490), "ENEV GROUP HOLIDAY", font=small, fill=(200, 215, 218))

image.save(TARGET, "JPEG", quality=88, optimize=True)
print(f"Saved {TARGET.relative_to(ROOT)}")
