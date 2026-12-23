#!/usr/bin/env python3
"""Sadece Python standart kütüphanesiyle PWA PNG ikonları (192x192 ve 512x512) üretir."""

import struct
import zlib
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "icons"


def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def render_icon(size: int) -> bytes:
    rows = []
    cx = size / 2
    cy = size / 2
    corner_r = size * 0.22

    for y in range(size):
        row = bytearray([0])  # filter type 0
        for x in range(size):
            # Rounded square mask
            dx = max(abs(x - cx) - (size / 2 - corner_r), 0.0)
            dy = max(abs(y - cy) - (size / 2 - corner_r), 0.0)
            in_bg = (dx * dx + dy * dy) <= (corner_r * corner_r)

            if not in_bg:
                row.extend((0, 0, 0, 0))
                continue

            # Subtle diagonal teal-to-indigo gradient
            t = (x * 0.55 + y * 0.45) / size
            r = int(15 + (14 - 15) * t)
            g = int(118 + (165 - 118) * t)
            b = int(110 + (164 - 110) * t)

            # Simple crisp white briefcase + checkmark emblem
            nx = x / size
            ny = y / size
            in_white = False

            # Briefcase body
            if 0.22 <= nx <= 0.78 and 0.36 <= ny <= 0.75:
                # Rounded corners for body
                bx = max(0.28 - nx, nx - 0.72, 0.0)
                by = max(0.42 - ny, ny - 0.69, 0.0)
                if bx * bx + by * by <= 0.06 * 0.06:
                    in_white = True

            # Briefcase handle
            if 0.38 <= nx <= 0.62 and 0.24 <= ny <= 0.38:
                if nx <= 0.435 or nx >= 0.565 or ny <= 0.295:
                    in_white = True

            # Center horizontal accent bar (cutout effect)
            if 0.22 <= nx <= 0.78 and 0.50 <= ny <= 0.545:
                in_white = False

            # Small golden badge dot on top-right
            adx = nx - 0.74
            ady = ny - 0.30
            if adx * adx + ady * ady <= 0.085 * 0.085:
                row.extend((250, 204, 21, 255))
                continue

            if in_white:
                row.extend((248, 250, 252, 255))
            else:
                row.extend((r, g, b, 255))
        rows.append(bytes(row))

    raw_data = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw_data, 9))
        + png_chunk(b"IEND", b"")
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for sz in (192, 512):
        path = OUT_DIR / f"icon-{sz}.png"
        path.write_bytes(render_icon(sz))
        print(f"[OK] {path}")


if __name__ == "__main__":
    main()
