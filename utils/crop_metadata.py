"""Carry original metadata alongside Crop Board's Qt-encoded image pixels."""

import os
import tempfile

from utils.atomic_output import staged_output


_PNG = b"\x89PNG\r\n\x1a\n"
_PNG_METADATA = (b"tEXt", b"zTXt", b"iTXt", b"eXIf")
_WEBP_METADATA = (b"ICCP", b"EXIF", b"XMP ")


def _chunks(file, png):
    """Yield the chunk type, payload length and end offset without reading pixels."""
    limit = os.fstat(file.fileno()).st_size
    if png:
        if file.read(8) != _PNG:
            return
    else:
        header = file.read(12)
        if header[:4] != b"RIFF" or header[8:] != b"WEBP":
            return
        riff_end = 8 + int.from_bytes(header[4:8], "little")
        if not 12 <= riff_end <= limit:
            raise ValueError("Incomplete WebP container.")
        limit = riff_end
    while file.tell() < limit:
        header = file.read(8)
        if len(header) != 8:
            raise ValueError("Incomplete image chunk header.")
        if png:
            length = int.from_bytes(header[:4], "big")
            kind = header[4:]
            end = file.tell() + length + 4  # PNG CRC
        else:
            kind = header[:4]
            length = int.from_bytes(header[4:], "little")
            end = file.tell() + length + (length % 2)  # RIFF padding
        if end > limit:
            raise ValueError("Incomplete image chunk.")
        yield kind, length, end
        if png and kind == b"IEND":
            break
        file.seek(end)


def read_crop_metadata(path):
    """Snapshot text, EXIF and WebP profiles for the currently displayed file."""
    extension = os.path.splitext(path)[1].lower()
    if extension not in (".png", ".webp"):
        return []
    png = extension == ".png"
    wanted = _PNG_METADATA if png else _WEBP_METADATA
    records = []
    with open(path, "rb") as file:
        for kind, _, end in _chunks(file, png):
            if kind in wanted:
                # Keep the original text encoding, translation, CRC and RIFF padding.
                file.seek(-8, os.SEEK_CUR)
                records.append((kind, file.read(end - file.tell())))
    return records


def _copy_chunk(source, output, end):
    source.seek(-8, os.SEEK_CUR)
    while source.tell() < end:
        data = source.read(min(1024 * 1024, end - source.tell()))
        if not data:
            raise OSError("Incomplete encoded crop.")
        output.write(data)


def _write_png(source, output, metadata):
    output.write(_PNG)
    for kind, _, end in _chunks(source, png=True):
        if kind not in _PNG_METADATA:
            _copy_chunk(source, output, end)
        if kind == b"IHDR":
            for _, record in metadata:
                output.write(record)


def _write_webp(source, output, metadata, size):
    # Qt may write a simple VP8/VP8L file. EXIF, XMP and ICC need a VP8X
    # header describing the newly cropped canvas and the encoded alpha plane.
    records = dict(metadata)
    flags = sum(bit for key, bit in ((b"ICCP", 0x20), (b"EXIF", 0x08), (b"XMP ", 0x04))
                if key in records)
    output.write(b"RIFF" + bytes(4) + b"WEBP")
    output.write(b"VP8X" + (10).to_bytes(4, "little") + bytes(4))
    for dimension in size:
        output.write((dimension - 1).to_bytes(3, "little"))
    output.write(records.get(b"ICCP", b""))
    for kind, length, end in _chunks(source, png=False):
        if kind == b"VP8X":
            flags |= source.read(1)[0] & 0x10
        elif kind not in _WEBP_METADATA:
            if kind == b"VP8L" and length >= 5:
                header = source.read(5)
                flags |= header[4] & 0x10
                source.seek(-5, os.SEEK_CUR)
            _copy_chunk(source, output, end)
    output.write(records.get(b"EXIF", b""))
    output.write(records.get(b"XMP ", b""))
    riff_size = output.tell() - 8
    output.seek(4)
    output.write(riff_size.to_bytes(4, "little"))
    output.seek(20)
    output.write(bytes([flags]))


def save_crop_pixmap(pixmap, path, metadata):
    with staged_output(path) as output_path:
        if not metadata:
            if not pixmap.save(output_path, quality=-1):
                raise OSError("The image encoder could not write the crop.")
            return
        # Keep Qt's pixel depth, alpha and encoder settings. Attach metadata
        # to its compressed output without a second full-resolution decode.
        extension = os.path.splitext(path)[1].lower()
        with tempfile.TemporaryDirectory(prefix="a5-crop-") as scratch:
            encoded = os.path.join(scratch, "pixels" + extension)
            if not pixmap.save(encoded, quality=-1):
                raise OSError("The image encoder could not write the crop.")
            with open(encoded, "rb") as source, open(output_path, "wb") as output:
                if extension == ".png":
                    _write_png(source, output, metadata)
                else:
                    _write_webp(source, output, metadata, (pixmap.width(), pixmap.height()))
