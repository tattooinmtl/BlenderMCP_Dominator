"""Generate a tiny placeholder icon for the MiniMax plugin.

Produces a 64x64 PNG with a Blender-orange background and a darker cube-like
square in the middle. Pure stdlib so it runs anywhere with Python 3.11+.

The MiniMax Plugin V1 spec requires the icon bytes to match a real PNG/JPEG
file extension. The install script (install_connector.ps1) will keep this
placeholder unless the user explicitly points it at a real icon from the
bundled category-icons pool.
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path


SIZE = 64
BG = (0xE8, 0x6A, 0x12, 0xFF)        # Blender orange
BORDER = (0x33, 0x33, 0x33, 0xFF)
CUBE = (0x33, 0x33, 0x33, 0xFF)
CUBE_TOP = (0x55, 0x55, 0x55, 0xFF)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    length = struct.pack(">I", len(data))
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return length + tag + data + struct.pack(">I", crc)


def make_png(width: int, height: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Build a minimal RGBA PNG from a flat list of (R,G,B,A) tuples."""
    if len(pixels) != width * height:
        raise ValueError("Pixel count mismatch.")

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)

    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter byte
        for x in range(width):
            r, g, b, a = pixels[y * width + x]
            raw += bytes((r, g, b, a))
    idat = zlib.compress(bytes(raw), 9)

    return sig + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def main(out: Path) -> None:
    pixels: list[tuple[int, int, int, int]] = []
    # Cube body roughly 16..48, top edge tapered
    for y in range(SIZE):
        for x in range(SIZE):
            # outer border
            if x < 2 or x >= SIZE - 2 or y < 2 or y >= SIZE - 2:
                pixels.append(BORDER)
                continue
            # simple isometric-ish cube
            if 16 <= x <= 48 and 24 <= y <= 56:
                # top face
                if 16 <= x <= 48 and 16 <= y < 24:
                    pixels.append(CUBE_TOP)
                else:
                    pixels.append(CUBE)
                continue
            pixels.append(BG)
    out.write_bytes(make_png(SIZE, SIZE, pixels))
    print(f"Wrote {out}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "connector" / "icon.png"
    main(target)
