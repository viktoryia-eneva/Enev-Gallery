r"""Make the icons the admin app gets on a phone's home screen: the round
logo on a cream square (a see-through icon turns black on iPhones).

Usage (from the repo root): backend\.venv\Scripts\python tools\make_app_icons.py
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "backend" / "assets" / "logo.png"
PUBLIC = ROOT / "frontend" / "public"
CREAM = (255, 245, 232)

logo = Image.open(LOGO).convert("RGBA")
# name, size, share of the square the logo fills ("maskable" icons are cut
# to a circle or rounded square by Android, so the logo stays in the middle 80%)
for name, size, share in (("app-icon-192.png", 192, 0.86), ("app-icon-512.png", 512, 0.86),
                          ("app-icon-maskable-512.png", 512, 0.72), ("apple-touch-icon.png", 180, 0.86)):
    icon = Image.new("RGBA", (size, size), CREAM)
    side = round(size * share)
    badge = logo.resize((side, side), Image.Resampling.LANCZOS)
    icon.alpha_composite(badge, ((size - side) // 2, (size - side) // 2))
    icon.convert("RGB").save(PUBLIC / name, optimize=True)
    print(f"Saved frontend/public/{name}")
