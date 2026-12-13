"""Videos: short clips (a trip's highlights), uploaded as they are.

The clip is never re-encoded (the free server is too slow for that, and the
agency's clips already carry the logo). FFmpeg only re-packs it:
  * everything but one picture and one sound track is dropped, together with
    all metadata, so a phone's location (GPS) never goes public;
  * the index moves to the front ("faststart"), so it plays while it loads;
and takes one still from it as the poster shown before it plays.

FFmpeg comes from the system (the Docker image installs it), or from
GALLERY_FFMPEG / GALLERY_FFPROBE.
"""
import json
import shutil
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image

from config import setting

MAX_UPLOAD_BYTES = 300 * 1024 * 1024  # a 30 s phone clip is 30-50 MB
MAX_SECONDS = 180
# Large enough to be the album's cover and its Facebook picture when the
# trip has only a video
POSTER_SIDE = 1600
# What browsers on phones and computers all play inside an MP4
PLAYABLE = {"h264", "hevc", "av1", "vp9"}


class NotAVideo(ValueError):
    pass


def _tool(name: str) -> str:
    found = setting(f"GALLERY_{name.upper()}") or shutil.which(name)
    if not found:
        raise RuntimeError(f"{name} is not installed")
    return found


def _run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, timeout=timeout, check=False)


def probe(path: Path) -> dict:
    """Width and height as shown (a phone's upright clip is taller than
    wide), length in seconds and the picture's codec."""
    result = _run([
        _tool("ffprobe"), "-v", "error", "-print_format", "json",
        "-show_entries", "format=duration:stream=codec_type,codec_name,width,height"
        ":stream_side_data=rotation:stream_tags=rotate",
        str(path),
    ], timeout=60)
    if result.returncode != 0:
        raise NotAVideo("Not a video file")
    info = json.loads(result.stdout or b"{}")
    picture = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"
                    and s.get("width") and s.get("height")), None)
    if picture is None:
        raise NotAVideo("Not a video file")
    try:
        seconds = float(info.get("format", {}).get("duration") or 0)
    except ValueError:
        seconds = 0
    if seconds <= 0:
        raise NotAVideo("Not a video file")

    rotation = picture.get("tags", {}).get("rotate") or next(
        (d.get("rotation") for d in picture.get("side_data_list", []) if "rotation" in d), 0)
    width, height = picture["width"], picture["height"]
    if abs(int(float(rotation or 0))) % 180 == 90:
        width, height = height, width
    return {"width": width, "height": height, "seconds": round(seconds, 2),
            "codec": picture.get("codec_name", "")}


def prepare(source: Path, target: Path) -> dict:
    """Check the clip and write the re-packed MP4 to `target`."""
    info = probe(source)
    if info["codec"] not in PLAYABLE:
        raise NotAVideo("This video format does not play in browsers")
    if info["seconds"] > MAX_SECONDS:
        raise NotAVideo("The video is too long")
    args = [
        _tool("ffmpeg"), "-v", "error", "-y", "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-movflags", "+faststart",
    ]
    if info["codec"] == "hevc":
        args += ["-tag:v", "hvc1"]  # how Safari wants an H.265 clip labelled
    result = _run(args + ["-f", "mp4", str(target)], timeout=300)
    if result.returncode != 0 or not target.exists() or target.stat().st_size == 0:
        raise NotAVideo("The video could not be read")
    return info


def poster(clip: Path, seconds: float) -> bytes:
    """A JPEG still from about one second in (the very first frame is often
    black), at most POSTER_SIDE px, upright."""
    at = min(1.0, seconds / 3)
    result = _run([
        _tool("ffmpeg"), "-v", "error", "-ss", f"{at:.2f}", "-i", str(clip),
        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-",
    ], timeout=60)
    if result.returncode != 0 or not result.stdout:
        raise NotAVideo("The video could not be read")
    image = Image.open(BytesIO(result.stdout)).convert("RGB")
    image.thumbnail((POSTER_SIDE, POSTER_SIDE), Image.Resampling.LANCZOS)
    out = BytesIO()
    image.save(out, "JPEG", quality=85, optimize=True, progressive=True)
    return out.getvalue()
