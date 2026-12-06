r"""Make the icons the admin app gets on a phone's home screen: the round
company logo with "ENEV GALLERY" in place of "ENEV GROUP", on cream (a
see-through icon turns black on iPhones). Only these icons change: the logo
burned into the photos stays the real one.

Usage (from the repo root): backend\.venv\Scripts\python tools\make_app_icons.py
Needs the Times New Roman font that comes with Windows.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "docs" / "design" / "logo.webp"  # 960 x 960
PUBLIC = ROOT / "frontend" / "public"
FONT = Path("C:/Windows/Fonts/timesbd.ttf")
CREAM = (255, 245, 232)
SHADOW = (10, 30, 30)
TEXT = "ENEV GALLERY"

# Where "ENEV GROUP" sits in the 960 px logo, and the room for the new name
TOP, BOTTOM, LEFT, RIGHT = 546, 646, 140, 830
TEXT_TOP, TEXT_WIDTH, TEXT_HEIGHT = 556, 660, 78
RING = 0.948  # the gold ring fills this share of the square (as in make_logo.py)


def gallery_logo() -> Image.Image:
    logo = Image.open(SOURCE).convert("RGB")
    px = logo.load()

    # Paint over "ENEV GROUP": each column blends from the clean row above
    # the words to the clean row below them, then the patch is softened
    for x in range(LEFT, RIGHT):
        above, below = px[x, TOP], px[x, BOTTOM]
        for y in range(TOP + 1, BOTTOM):
            t = (y - TOP) / (BOTTOM - TOP)
            px[x, y] = tuple(round(above[i] * (1 - t) + below[i] * t) for i in range(3))
    patch = logo.crop((LEFT - 6, TOP, RIGHT + 6, BOTTOM)).filter(ImageFilter.GaussianBlur(3))
    logo.paste(patch.crop((6, 2, patch.width - 6, patch.height - 2)), (LEFT, TOP + 2))

    # The new name, as large as fits
    size = 120
    while True:
        font = ImageFont.truetype(str(FONT), size)
        left, top, right, bottom = font.getbbox(TEXT)
        if right - left <= TEXT_WIDTH and bottom - top <= TEXT_HEIGHT:
            break
        size -= 1
    x = (logo.width - (right - left)) / 2 - left
    y = TEXT_TOP + (TEXT_HEIGHT - (bottom - top)) / 2 - top
    letters = Image.new("L", logo.size, 0)
    ImageDraw.Draw(letters).text((x, y), TEXT, font=font, fill=255)

    # A soft dark shadow, then gold that runs light to dark like the logo's
    shadow = letters.filter(ImageFilter.GaussianBlur(3))
    logo.paste(SHADOW, (3, 4), shadow)
    logo.paste(Image.new("RGB", logo.size, SHADOW), (0, 0), shadow.point(lambda v: v * 0.7))
    stops = ((255, 236, 170), (232, 176, 90), (160, 100, 35))
    gradient = Image.new("RGB", (1, 100))
    for i in range(100):
        t = i / 99
        a, b, f = (stops[0], stops[1], t * 2) if t < 0.5 else (stops[1], stops[2], (t - 0.5) * 2)
        gradient.putpixel((0, i), tuple(round(a[k] + (b[k] - a[k]) * f) for k in range(3)))
    gold = Image.new("RGB", logo.size)
    gold.paste(gradient.resize((logo.width, 80)), (0, TEXT_TOP - 2))
    logo.paste(gold, (0, 0), letters)

    # Only the round badge: the square corners become see-through
    big = logo.width * 4
    radius, centre = big * RING / 2, big / 2
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((centre - radius, centre - radius, centre + radius, centre + radius), fill=255)
    logo = logo.convert("RGBA")
    logo.putalpha(mask.resize(logo.size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.6)))
    return logo


def icon(logo: Image.Image, size: int, share: float) -> Image.Image:
    image = Image.new("RGBA", (size, size), CREAM)
    side = round(size * share)
    image.alpha_composite(logo.resize((side, side), Image.Resampling.LANCZOS),
                          ((size - side) // 2, (size - side) // 2))
    return image.convert("RGB")


logo = gallery_logo()
# "maskable": Android cuts the icon to a circle or rounded square, so the
# badge stays inside the middle 80%
for name, size, share in (("app-icon-192.png", 192, 0.86), ("app-icon-512.png", 512, 0.86),
                          ("app-icon-maskable-512.png", 512, 0.72), ("apple-touch-icon.png", 180, 0.86)):
    icon(logo, size, share).save(PUBLIC / name, optimize=True)
    print(f"Saved frontend/public/{name}")
