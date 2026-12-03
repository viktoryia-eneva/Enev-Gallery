"""Turning an uploaded photo into the two files the gallery keeps.

Every photo is turned upright, made at most FULL_SIDE pixels on its long
side and gets the round Enev Group logo bottom-right, burned into the
pixels. A small copy (THUMB_SIDE) is made from the logo'd photo for the
photo wall. All metadata is dropped on the way, including the GPS position
phones write into photos. The uploaded original is never kept.
"""
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

FULL_SIDE = 2560
THUMB_SIDE = 800
FULL_QUALITY = 86
THUMB_QUALITY = 78
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
# A photo bigger than this many pixels is refused (also stops "zip bomb" images)
MAX_PIXELS = 80_000_000
FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}

# Logo size as a share of the photo's shorter side, and its distance from the edges
LOGO_SHARE = 0.15
MARGIN_SHARE = 0.025
LOGO_OPACITY = 0.92

LOGO_FILE = Path(__file__).resolve().parent / "assets" / "logo.png"
_logo: Image.Image | None = None

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class NotAPhoto(ValueError):
    pass


def _logo_image() -> Image.Image:
    global _logo
    if _logo is None:
        _logo = Image.open(LOGO_FILE).convert("RGBA")
    return _logo


def add_logo(photo: Image.Image) -> Image.Image:
    """The photo with the logo bottom-right (a new RGB image)."""
    photo = photo.convert("RGBA")
    short = min(photo.size)
    side = max(48, round(short * LOGO_SHARE))
    margin = max(8, round(short * MARGIN_SHARE))
    logo = _logo_image().resize((side, side), Image.Resampling.LANCZOS)
    if LOGO_OPACITY < 1:
        alpha = logo.getchannel("A").point(lambda a: round(a * LOGO_OPACITY))
        logo.putalpha(alpha)
    position = (photo.width - side - margin, photo.height - side - margin)
    photo.alpha_composite(logo, position)
    return photo.convert("RGB")


def _jpeg(image: Image.Image, quality: int) -> bytes:
    out = BytesIO()
    image.save(out, "JPEG", quality=quality, optimize=True, progressive=True)
    return out.getvalue()


def process(data: bytes) -> dict:
    """{'full': jpeg bytes, 'thumb': jpeg bytes, 'width', 'height'} or NotAPhoto."""
    if not data:
        raise NotAPhoto("Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise NotAPhoto("The file is too big")
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format not in FORMATS:
                raise NotAPhoto("Not a JPEG, PNG or WebP photo")
            if source.width * source.height > MAX_PIXELS:
                raise NotAPhoto("The photo has too many pixels")
            source.seek(0)  # MPO (some phones): use the first picture
            photo = ImageOps.exif_transpose(source)
            photo.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, EOFError) as error:
        raise NotAPhoto("Not a photo the gallery can read") from error

    if photo.mode not in ("RGB", "RGBA"):
        photo = photo.convert("RGBA" if "A" in photo.getbands() else "RGB")
    if photo.mode == "RGBA":
        # Transparent parts become cream, the gallery's paper colour
        background = Image.new("RGB", photo.size, (255, 245, 232))
        background.paste(photo, mask=photo.getchannel("A"))
        photo = background

    photo.thumbnail((FULL_SIDE, FULL_SIDE), Image.Resampling.LANCZOS)
    full = add_logo(photo)
    thumb = full.copy()
    thumb.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.Resampling.LANCZOS)

    # A fresh image has no EXIF, so nothing (GPS, camera, owner) is carried over
    return {
        "full": _jpeg(full, FULL_QUALITY),
        "thumb": _jpeg(thumb, THUMB_QUALITY),
        "width": full.width,
        "height": full.height,
    }


OG_SIZE = (1200, 630)


def share_image(data: bytes) -> bytes:
    """The 1200x630 picture Facebook shows for a link, cut from the cover.
    The cut keeps the bottom of the photo, so the logo (bottom-right) stays."""
    with Image.open(BytesIO(data)) as source:
        photo = source.convert("RGB")
    ratio = OG_SIZE[0] / OG_SIZE[1]
    if photo.width / photo.height > ratio:
        width = round(photo.height * ratio)
        box = (photo.width - width, 0, photo.width, photo.height)  # keep the right side
    else:
        height = round(photo.width / ratio)
        box = (0, photo.height - height, photo.width, photo.height)  # keep the bottom
    picture = photo.crop(box).resize(OG_SIZE, Image.Resampling.LANCZOS)
    return _jpeg(picture, 84)
