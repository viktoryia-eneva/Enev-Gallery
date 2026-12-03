from io import BytesIO

import pytest
from PIL import Image

import photos


def make_photo(size=(4000, 3000), color=(40, 120, 200), fmt="JPEG", exif=None, mode="RGB"):
    out = BytesIO()
    image = Image.new(mode, size, color)
    params = {"exif": exif} if exif is not None else {}
    image.save(out, fmt, **params)
    return out.getvalue()


def opened(data):
    return Image.open(BytesIO(data))


def test_a_big_photo_is_made_smaller_and_keeps_its_shape():
    made = photos.process(make_photo((4000, 3000)))
    assert (made["width"], made["height"]) == (2560, 1920)
    assert opened(made["full"]).size == (2560, 1920)
    assert max(opened(made["thumb"]).size) == 800


def test_a_small_photo_is_not_blown_up():
    made = photos.process(make_photo((1200, 900)))
    assert (made["width"], made["height"]) == (1200, 900)


def test_the_logo_sits_bottom_right_and_nowhere_else():
    made = opened(photos.process(make_photo((2000, 1500), color=(255, 255, 255)))["full"]).convert("RGB")
    short = 1500
    side = round(short * photos.LOGO_SHARE)
    margin = round(short * photos.MARGIN_SHARE)
    centre = (2000 - margin - side // 2, 1500 - margin - side // 2)
    r, g, b = made.getpixel(centre)
    assert not (r > 230 and g > 230 and b > 230), "the logo covers the bottom-right corner"
    for corner in ((30, 30), (1970, 30), (30, 1470), (1000, 750)):
        assert min(made.getpixel(corner)) > 240, "the rest of the photo is untouched"


def test_location_and_camera_data_are_dropped():
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"          # camera maker
    exif[0x8825] = {2: (42.0, 41.0, 0.0)}  # GPS block
    made = photos.process(make_photo(exif=exif.tobytes()))
    for data in (made["full"], made["thumb"]):
        image = opened(data)
        assert not image.getexif(), "no EXIF at all in the saved files"
        assert "exif" not in image.info


def test_a_sideways_phone_photo_is_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate 90°" as phones write it
    made = photos.process(make_photo((3000, 2000), exif=exif.tobytes()))
    assert made["width"] < made["height"]


def test_png_with_transparency_and_webp_are_accepted():
    assert photos.process(make_photo((800, 600), fmt="PNG", mode="RGBA", color=(0, 0, 0, 0)))["width"] == 800
    assert photos.process(make_photo((800, 600), fmt="WEBP"))["width"] == 800


@pytest.mark.parametrize("data", [b"", b"hello", b"%PDF-1.7 not a photo", make_photo(fmt="GIF")])
def test_things_that_are_not_photos_are_refused(data):
    with pytest.raises(photos.NotAPhoto):
        photos.process(data)


def test_a_photo_with_too_many_pixels_is_refused(monkeypatch):
    monkeypatch.setattr(photos, "MAX_PIXELS", 1000)
    with pytest.raises(photos.NotAPhoto):
        photos.process(make_photo((100, 100)))
