"""Build ModernTtk's embedded high-DPI dual-layer icon atlas (`modernttk/_icon_atlas.bin`).

Runs ModernRust's `build_ttk_atlas` exporter (using `resvg` + `tiny-skia` for exact
subpixel anti-aliasing matching ModernRust) and compresses each icon's 64x64 alpha masks
with per-icon zlib chunks so ModernTtk starts in <1 ms and renders any icon in ~0.05 ms
with zero runtime SVG dependencies.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

MODERNRUST_DIR = Path(r"P:\ModernRust")
MODERNTTK_ATLAS = Path(__file__).resolve().parent.parent / "modernttk" / "_icon_atlas.bin"


def build() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        raw_path = Path(tmp) / "ttk_atlas_raw.bin"
        cmd = [
            "cargo",
            "run",
            "--release",
            "--example",
            "build_ttk_atlas",
            "--",
            str(raw_path),
        ]
        print("Running:", " ".join(cmd))
        subprocess.run(cmd, cwd=str(MODERNRUST_DIR), check=True)

        data = raw_path.read_bytes()
        pos = 0
        magic = data[pos : pos + 4]
        pos += 4
        if magic != b"MRAT":
            raise RuntimeError(f"Unexpected magic: {magic!r}")
        px, count = struct.unpack_from("<HI", data, pos)
        pos += 6
        plane_bytes = px * px

        def read_str() -> str:
            nonlocal pos
            (n,) = struct.unpack_from("<H", data, pos)
            pos += 2
            s = data[pos : pos + n].decode("utf-8")
            pos += n
            return s

        index: dict[str, list] = {}
        blobs: list[bytes] = []
        offset = 0

        for _ in range(count):
            snake = read_str()
            label = read_str()
            category = read_str()
            flags = data[pos]
            pos += 1

            fg = data[pos : pos + plane_bytes]
            pos += plane_bytes
            acc = b""
            wh = b""
            if flags & 1:
                acc = data[pos : pos + plane_bytes]
                pos += plane_bytes
            if flags & 2:
                wh = data[pos : pos + plane_bytes]
                pos += plane_bytes

            payload = fg + acc + wh
            comp = zlib.compress(payload, level=9)
            index[snake] = [label, category, flags, offset, len(comp)]
            blobs.append(comp)
            offset += len(comp)

        header_bytes = zlib.compress(
            json.dumps({"px": px, "icons": index}, separators=(",", ":")).encode("utf-8"),
            level=9,
        )
        out = bytearray()
        out.extend(b"MTKI")  # ModernTtk Icon Atlas v1
        out.extend(struct.pack("<HI", 1, len(header_bytes)))
        out.extend(header_bytes)
        for b in blobs:
            out.extend(b)

        MODERNTTK_ATLAS.write_bytes(bytes(out))
        kb = len(out) / 1024.0
        print(f"Wrote {count} icons ({px}x{px}) to {MODERNTTK_ATLAS} ({kb:.1f} KB)")


if __name__ == "__main__":
    build()
