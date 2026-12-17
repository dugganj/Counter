# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import logging
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import Utils as ut

# S10.15: Counter's own icon, an original design: a small abacus on a teal tile, white frame and rods, amber beads, one bead in each row counted across.
ICON_FILE = Path(__file__).resolve().parent / "Counter.ico"
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
SUPERSAMPLE = 4
TILE = (0x0F, 0x6E, 0x74)
FRAME = (0xFF, 0xFF, 0xFF)
ROD = (0xCF, 0xE6, 0xE7)
BEAD = (0xF2, 0xB1, 0x3B)
CORNER = 0.22
FRAME_BOX = (0.17, 0.20, 0.83, 0.80)
FRAME_WIDTH = 0.065
ROD_WIDTH = 0.03
RODS = [0.35, 0.50, 0.65]
BEAD_SIZE = (0.10, 0.11)
# The beads of each row, as their centres across the frame: some pushed left, the counted ones pushed right.
BEADS = [[0.30, 0.41, 0.70], [0.30, 0.59, 0.70], [0.30, 0.41, 0.52]]
# At 24 pixels and below, a simpler abacus: two rods of two beads, bigger, in a bigger frame.
SMALL_FRAME_BOX = (0.12, 0.16, 0.88, 0.84)
SMALL_FRAME_WIDTH = 0.085
SMALL_ROD_WIDTH = 0.06
SMALL_RODS = [0.38, 0.62]
SMALL_BEAD_SIZE = (0.17, 0.18)
SMALL_BEADS = [[0.32, 0.68], [0.32, 0.50]]
SMALL_SIZE = 24
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def grid(size):
    n = size * SUPERSAMPLE
    axis = (np.arange(n) + 0.5) / n
    ret = np.meshgrid(axis, axis)
    return ret


def roundedSquare(x, y):
    dx = np.maximum(np.abs(x - 0.5) - (0.5 - CORNER), 0)
    dy = np.maximum(np.abs(y - 0.5) - (0.5 - CORNER), 0)
    ret = (dx * dx + dy * dy) <= CORNER * CORNER
    return ret


def paint(image, mask, color):
    image[mask, 0] = color[0]
    image[mask, 1] = color[1]
    image[mask, 2] = color[2]
    image[mask, 3] = 255


def drawIcon(size):
    x, y = grid(size)
    image = np.zeros(x.shape + (4,), dtype=np.float64)
    tile = roundedSquare(x, y)
    paint(image, tile, TILE)
    if size <= SMALL_SIZE:
        box, width, rodWidth, rods, beadSize, beads = SMALL_FRAME_BOX, SMALL_FRAME_WIDTH, SMALL_ROD_WIDTH, SMALL_RODS, SMALL_BEAD_SIZE, SMALL_BEADS
    else:
        box, width, rodWidth, rods, beadSize, beads = FRAME_BOX, FRAME_WIDTH, ROD_WIDTH, RODS, BEAD_SIZE, BEADS
    left, top, right, bottom = box
    for rodY in rods:
        paint(image, (np.abs(y - rodY) <= rodWidth / 2) & (x > left) & (x < right), ROD)
    outer = (x >= left) & (x <= right) & (y >= top) & (y <= bottom)
    inner = (x > left + width) & (x < right - width) & (y > top + width) & (y < bottom - width)
    paint(image, outer & ~inner, FRAME)
    beadWidth = beadSize[0] / 2
    beadHeight = beadSize[1] / 2
    for rodY, centres in zip(rods, beads):
        for centreX in centres:
            paint(image, ((x - centreX) / beadWidth) ** 2 + ((y - rodY) / beadHeight) ** 2 <= 1, BEAD)
    n = size
    ret = image.reshape(n, SUPERSAMPLE, n, SUPERSAMPLE, 4).mean(axis=(1, 3))
    alpha = ret[..., 3:4]
    # Colours are averaged by their coverage, so the edges blend into the background rather than into black.
    weighted = (image[..., :3] * (image[..., 3:4] / 255.0)).reshape(n, SUPERSAMPLE, n, SUPERSAMPLE, 3).mean(axis=(1, 3))
    rgb = np.where(alpha > 0, weighted / np.maximum(alpha / 255.0, 1e-9), 0)
    ret = np.concatenate([rgb, alpha], axis=2).round().clip(0, 255).astype(np.uint8)
    return ret


def pngChunk(kind, data):
    ret = struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return ret


def pngBytes(pixels):
    height, width = pixels.shape[:2]
    rows = b"".join(map(lambda x: b"\x00" + x.tobytes(), pixels))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ret = PNG_SIGNATURE + pngChunk(b"IHDR", header) + pngChunk(b"IDAT", zlib.compress(rows, 9)) + pngChunk(b"IEND", b"")
    return ret


def icoBytes(images):
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = b""
    data = b""
    for size, png in images:
        dimension = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    ret = header + entries + data
    return ret


def main():
    ut.setUpLogging()
    images = list(map(lambda x: (x, pngBytes(drawIcon(x))), SIZES))
    ICON_FILE.write_bytes(icoBytes(images))
    preview = ICON_FILE.with_name("Counter-256.png")
    preview.write_bytes(images[-1][1])
    logging.info(f"wrote {ICON_FILE} ({len(SIZES)} sizes) and {preview.name}")


if __name__ == "__main__":
    main()
