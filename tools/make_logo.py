"""Make backend/assets/logo.png from the company logo: the round badge only,
with the square background around it made transparent.

Usage (from the repo root): backend\\.venv\\Scripts\\python tools\\make_logo.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "docs" / "design" / "logo.webp"
TARGET = ROOT / "backend" / "assets" / "logo.png"

# The gold ring of the badge fills this share of the square image
RING = 0.948
SIZE = 512

logo = Image.open(SOURCE).convert("RGBA")
side = min(logo.size)
logo = logo.crop(((logo.width - side) // 2, (logo.height - side) // 2,
                  (logo.width + side) // 2, (logo.height + side) // 2))

# Draw the circle 4x larger and shrink it, for a smooth edge
big = side * 4
mask = Image.new("L", (big, big), 0)
radius = big * RING / 2
centre = big / 2
ImageDraw.Draw(mask).ellipse((centre - radius, centre - radius, centre + radius, centre + radius), fill=255)
mask = mask.resize((side, side), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))

logo.putalpha(mask)
logo = logo.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
TARGET.parent.mkdir(parents=True, exist_ok=True)
logo.save(TARGET, optimize=True)
print(f"Saved {TARGET.relative_to(ROOT)} ({SIZE}x{SIZE})")
