"""Bounded structural and scanline validation for screenshots and icon layers."""

import struct
import zlib

MAX_FILE = 64 * 1024 * 1024
MAX_PIXELS = 16 * 1024 * 1024
SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def dimensions(size):
    try:
        width, height = map(int, size.split("x"))
    except ValueError:
        raise ValueError("Use WIDTHxHEIGHT, for example 1600x900.") from None
    if min(width, height) < 1 or width * height > MAX_PIXELS or size != f"{width}x{height}":
        raise ValueError("Choose positive dimensions up to 16 megapixels.")
    return width, height


def validate_png(stream, size, *, read_pixels=False):
    """Check the actual pixel stream, not just the PNG signature or a success receipt."""
    width, height = dimensions(size)
    if stream.read(8) != SIGNATURE:
        raise ValueError("Expected a PNG signature.")
    decoder = zlib.decompressobj()
    seen = set()
    previous = None
    stride = expected = produced = 0
    filtered = bytearray()
    palette = 0
    transparency = b""
    while True:
        header = stream.read(8)
        if len(header) != 8:
            raise ValueError("Incomplete PNG.")
        length, tag = struct.unpack(">I4s", header)
        if stream.tell() + length + 4 > MAX_FILE:
            raise ValueError("PNG exceeds 64 MiB.")
        data = stream.read(length)
        checksum = stream.read(4)
        if len(data) != length or checksum != struct.pack(">I", zlib.crc32(data, zlib.crc32(tag))):
            raise ValueError("Damaged PNG chunk.")
        if not seen and tag != b"IHDR":
            raise ValueError("Missing PNG header.")
        if tag == b"IHDR":
            if seen or length != 13:
                raise ValueError("Invalid PNG header.")
            w, h, depth, color, compression, method, interlace = struct.unpack(">IIBBBBB", data)
            if (w, h) != (width, height):
                raise ValueError("Unexpected PNG dimensions.")
            if depth != 8 or color not in CHANNELS or compression or method or interlace:
                raise ValueError("Expected a non-interlaced 8-bit PNG.")
            stride = 1 + width * CHANNELS[color]
            expected = height * stride
        elif tag == b"PLTE":
            if (tag in seen or b"IDAT" in seen or not 0 < length <= 768 or length % 3 or color in (0, 4)):
                raise ValueError("Invalid PNG palette.")
            palette = length // 3
        elif tag == b"tRNS":
            valid = ((color == 0 and length == 2) or (color == 2 and length == 6)
                     or (color == 3 and 0 < length <= palette))
            if not valid or tag in seen or b"IDAT" in seen:
                raise ValueError("Invalid PNG transparency.")
            transparency = data
        elif tag == b"IDAT":
            if (b"IDAT" in seen and previous != tag) or (color == 3 and b"PLTE" not in seen):
                raise ValueError("Invalid PNG image data order.")
            try:
                rows = decoder.decompress(data, expected - produced + 1)
            except zlib.error:
                raise ValueError("Corrupt PNG compression stream.") from None
            if (produced + len(rows) > expected or decoder.unused_data or decoder.unconsumed_tail
                    or any(filter_id > 4 for filter_id in rows[-produced % stride::stride])):
                raise ValueError("Invalid PNG scanlines.")
            produced += len(rows)
            if read_pixels:
                filtered.extend(rows)
        elif tag == b"IEND":
            if length or not decoder.eof or produced != expected or stream.read(1):
                raise ValueError("Incomplete or trailing PNG image data.")
            if read_pixels:
                return color, palette, transparency, filtered
            return
        elif not tag[0] & 32:
            raise ValueError("Unsupported critical PNG chunk.")
        seen.add(tag)
        previous = tag
