"""Full-resolution decoding policy, separate from background cache budgets."""

import math
import os
import warnings
from contextlib import contextmanager

from PIL import AvifImagePlugin, Image
from PyQt6.QtCore import QFile, QSize
from PyQt6.QtGui import QColorSpace, QImage, QImageReader

from utils.file_ops import get_image_settings

MIB = 1024 * 1024
MAX_PREFETCH_IMAGE_BYTES = 256 * MIB
AVIF_SUPPORTED = AvifImagePlugin.SUPPORTED

# The thumbnail pool already controls concurrency. Avoid starting a native
# decoder thread for every logical core from each AVIF worker.
AvifImagePlugin.DEFAULT_MAX_THREADS = 1

# Pillow may allocate a GIF disposal canvas during seek(), before a caller can
# inspect the next frame's size. Enforce the configured pixel ceiling there too.
warnings.filterwarnings("error", category=Image.DecompressionBombWarning, module=r"^PIL\.Image$")


class ImageLoadError(Exception):
    pass


def apply_image_loading_settings():
    limit = get_image_settings()["max_decoded_image_mb"]
    QImageReader.setAllocationLimit(limit)
    # Pillow has its own pixel guard. Keep it consistent with our explicit
    # four-byte-per-pixel check, rather than disabling large-image protection.
    Image.MAX_IMAGE_PIXELS = limit * MIB // 4
    return limit


def check_image_size(width, height, limit_mb):
    required = width * height * 4
    if required > limit_mb * MIB:
        raise ImageLoadError(
            f"This image ({width:,} × {height:,}) requires approximately "
            f"{math.ceil(required / MIB):,} MiB of pixel memory. "
            f"Your limit is {limit_mb:,} MiB.\n\n"
            "Increase Maximum decoded image size in Settings → Resource Usage to allow this size."
        )


@contextmanager
def open_image_reader(path):
    # QImageReader(path).device() exposes a borrowed QFile. Concurrent reader
    # teardown can invalidate that Python wrapper. Own the device throughout
    # header inspection and decoding, then explicitly release its file handle.
    source = QFile(os.fspath(path))
    reader = QImageReader(source)
    try:
        reader.setAutoTransform(False)
        yield reader, source
    finally:
        reader.setDevice(None)
        source.close()


def _first_frame_size(reader, source, path):
    # Qt scans all GIF frames for reader.size(). Its decoder renders onto the
    # logical screen declared at the start of the file. Peek on the same device
    # used for decoding so a replacement file cannot invalidate the size check.
    if os.path.splitext(path)[1].lower() == ".gif" and reader.format() == b"gif":
        header = bytes(source.peek(10))
        if len(header) < 10:
            raise ImageLoadError("Unable to open image: incomplete GIF header.")
        width = int.from_bytes(header[6:8], "little")
        height = int.from_bytes(header[8:10], "little")
        if not width or not height:
            raise ImageLoadError("Unable to open image: GIF has no logical screen dimensions.")
        return QSize(width, height)
    return reader.size()


def read_full_image(path):
    limit = apply_image_loading_settings()
    with open_image_reader(path) as (reader, source):
        size = _first_frame_size(reader, source, path)
        if size.isValid():
            check_image_size(size.width(), size.height(), limit)
            effective_limit = QImageReader.allocationLimit()
            if 0 < effective_limit < limit:
                try:
                    check_image_size(size.width(), size.height(), effective_limit)
                except ImageLoadError as error:
                    raise ImageLoadError(
                        "The QT_IMAGEIO_MAXALLOC environment variable limits image "
                        f"decoding to {effective_limit} MiB. Raise or remove that "
                        "override and restart the application."
                    ) from error
        image = reader.read()
        if not image.isNull():
            return image
        if not can_fallback_to_avif(reader, source):
            raise ImageLoadError(f"Unable to open image: {reader.errorString()}")
    with open_avif_image(path, limit) as (image, _):
        return avif_to_qimage(image)


def can_fallback_to_avif(reader, source):
    if not AVIF_SUPPORTED or reader.error() != QImageReader.ImageReaderError.UnsupportedFormatError:
        return False
    # Inspect the container signature even when its filename ends in .jpg.
    prefix = bytes(source.peek(12))
    return prefix[4:8] == b"ftyp" and prefix[8:12] in (b"avif", b"avis", b"mif1", b"msf1")


@contextmanager
def open_avif_image(path, limit=None):
    if limit is None:
        limit = get_image_settings()["max_decoded_image_mb"]
    try:
        with open(path, "rb") as source:
            encoded_size = os.fstat(source.fileno()).st_size
            # Pillow gives libavif the entire compressed file at once.
            if encoded_size > limit * MIB:
                raise ImageLoadError(
                    f"The AVIF file exceeds the {limit:,} MiB image loading limit. "
                    "Increase Maximum decoded image size in Settings → Resource Usage "
                    "to allow this file."
                )
            with Image.open(source, formats=("AVIF",)) as image:
                check_image_size(image.width, image.height, limit)
                yield image, encoded_size
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise _pillow_limit_error(limit) from error
    except (OSError, ValueError, SyntaxError, RuntimeError) as error:
        raise ImageLoadError(f"Unable to open AVIF image: {error}") from error
    except MemoryError as error:
        raise ImageLoadError("Not enough memory to decode this AVIF image.") from error


def avif_to_qimage(image):
    pixel_format = {
        "L": QImage.Format.Format_Grayscale8,
        "RGB": QImage.Format.Format_RGB888,
        "RGBA": QImage.Format.Format_RGBA8888,
    }.get(image.mode)
    if pixel_format is None:
        raise ImageLoadError(f"Unable to display {image.mode} AVIF pixels.")
    stride = image.width * len(image.getbands())
    # Detach from the bytes buffer before the Pillow image and file are closed.
    decoded = QImage(image.tobytes(), image.width, image.height, stride, pixel_format).copy()
    if decoded.isNull():
        raise ImageLoadError("Not enough memory to display this AVIF image.")
    if profile := image.info.get("icc_profile"):
        color_space = QColorSpace.fromIccProfile(profile)
        if color_space.isValid():
            decoded.setColorSpace(color_space)
    return decoded


def _pillow_limit_error(limit):
    return ImageLoadError(
        f"This image exceeds the {limit:,} MiB decoded-image limit. "
        "Increase Maximum decoded image size in Settings → Resource Usage, "
        "then open the image again."
    )


@contextmanager
def open_limited_pil_image(path, limit):
    # Some Pillow codecs allocate a canvas inside Image.open(). Probe the header
    # first, and recheck the opened image in case the file changed.
    with open_image_reader(path) as (reader, source):
        size = _first_frame_size(reader, source, path)
        if size.isValid():
            check_image_size(size.width(), size.height(), limit)
    try:
        with Image.open(path) as image:
            check_image_size(image.width, image.height, limit)
            yield image
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise _pillow_limit_error(limit) from error


def read_pil_image(path, *, png_text=None):
    limit = apply_image_loading_settings()
    try:
        with open_limited_pil_image(path, limit) as image:
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
            pixels = image.convert(mode)
            if png_text is not None and image.format == "PNG":
                png_text.update(image.text)
            return pixels
    except (OSError, ValueError) as error:
        raise ImageLoadError(f"Unable to open image: {error}") from error
    except MemoryError as error:
        raise ImageLoadError(
            "Not enough memory to decode this image. Close other images or "
            "applications and try again."
        ) from error
