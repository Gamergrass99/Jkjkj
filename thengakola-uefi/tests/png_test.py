"""Host checks for the freestanding PNG adapter using generated files and the USB image."""

from ctypes import CDLL, POINTER, byref, c_int, c_size_t, c_uint32, c_void_p, string_at
from pathlib import Path
import os
import struct
import subprocess
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
SIGNATURE = b"\x89PNG\r\n\x1a\n"
ADAM7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
         (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def chunk(kind, contents):
    return struct.pack(">I", len(contents)) + kind + contents + struct.pack(">I", zlib.crc32(kind + contents))


def make_png(width, height, raw, color=6, depth=8, interlaced=False, palette=b""):
    header = struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlaced)
    return SIGNATURE + chunk(b"IHDR", header) + palette + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class PNGChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        directory = Path(cls.temporary.name)
        runtime = directory / "runtime.c"
        library = directory / "png.so"
        runtime.write_text(
            """
#include <stdlib.h>

static size_t live_allocations;
static int remaining = -1;

void *splash_alloc(size_t count)
{
    if (remaining == 0) return NULL;
    if (remaining > 0) --remaining;
    void *pointer = malloc(count);
    if (pointer) ++live_allocations;
    return pointer;
}

void splash_free(void *pointer)
{
    if (pointer) {
        --live_allocations;
        free(pointer);
    }
}

size_t allocations(void) { return live_allocations; }
void allocation_limit(int limit) { remaining = limit; }
"""
        )
        subprocess.run(
            [os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-ffreestanding", "-fno-builtin", "-fPIC", "-shared",
             str(ROOT / "src/png.c"), str(runtime), "-o", str(library)],
            check=True,
        )
        cls.decoder = CDLL(str(library))
        cls.decoder.decode_png.argtypes = [c_void_p, c_size_t, POINTER(c_void_p), POINTER(c_uint32), POINTER(c_uint32)]
        cls.decoder.decode_png.restype = c_int
        cls.decoder.splash_free.argtypes = [c_void_p]
        cls.decoder.allocations.restype = c_size_t
        cls.decoder.allocation_limit.argtypes = [c_int]

    def decode(self, source):
        pixels = c_void_p(1)
        width = c_uint32(1)
        height = c_uint32(1)
        if not self.decoder.decode_png(source, len(source), byref(pixels), byref(width), byref(height)):
            self.assertEqual((pixels.value, width.value, height.value), (None, 0, 0))
            self.assertEqual(self.decoder.allocations(), 0)
            return None
        rgba = string_at(pixels, width.value * height.value * 4)
        self.decoder.splash_free(pixels)
        self.assertEqual(self.decoder.allocations(), 0)
        return (width.value, height.value, rgba)

    def test_usb_art_file(self):
        original = (ROOT / "THENGAKOLA_USB/assets/thengakola.png").read_bytes()
        result = self.decode(original)
        self.assertIsNotNone(result)
        self.assertEqual(result[:2], struct.unpack_from(">II", original, 16))

    def test_rgba_stays_straight_alpha(self):
        pixels = bytes([255, 80, 30, 0, 30, 90, 200, 128])
        self.assertEqual(self.decode(make_png(2, 1, b"\x00" + pixels)), (2, 1, pixels))

    def test_palette_alpha_and_16bit_grayscale(self):
        palette = chunk(b"PLTE", b"\xff\x00\x00\x00\xff\x00") + chunk(b"tRNS", b"\x00\xff")
        encoded = make_png(2, 1, b"\x00\x00\x01", color=3, palette=palette)
        self.assertEqual(self.decode(encoded), (2, 1, bytes([255, 0, 0, 0, 0, 255, 0, 255])))
        encoded = make_png(1, 1, b"\x00\x9a\x30", color=0, depth=16)
        self.assertEqual(self.decode(encoded), (1, 1, bytes([154, 154, 154, 255])))

    def test_adam7_interlacing(self):
        width, height = 9, 7

        def pixel(x, y):
            return bytes([20 * x, 18 * y, (x + y) * 12, 255 - (x + y) * 15])

        scanlines = bytearray()
        for x0, y0, dx, dy in ADAM7:
            for y in range(y0, height, dy):
                scanlines.extend(b"\x00" + b"".join(pixel(x, y) for x in range(x0, width, dx)))
        rgba = b"".join(pixel(x, y) for y in range(height) for x in range(width))
        self.assertEqual(self.decode(make_png(width, height, scanlines, interlaced=True)), (width, height, rgba))

    def test_rejects_invalid_and_oversized_pngs(self):
        valid = make_png(1, 1, b"\x00\x00\x01\x02\xff")
        wrong_crc = valid[:-1] + bytes([valid[-1] ^ 1])
        for source in [b"not a PNG", valid[:-2], wrong_crc, valid + b"extra",
                       make_png(4097, 1, b""), make_png(4096, 2305, b"")]:
            with self.subTest(size=len(source)):
                self.assertIsNone(self.decode(source))

    def test_allocation_failures_leave_no_buffers(self):
        encoded = make_png(1, 1, b"\x00\x00\x01\x02\xff")
        try:
            for allocation_count in range(8):
                self.decoder.allocation_limit(allocation_count)
                self.decode(encoded)
        finally:
            self.decoder.allocation_limit(-1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
