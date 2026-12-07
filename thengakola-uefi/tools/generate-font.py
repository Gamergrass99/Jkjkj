#!/usr/bin/env python3
"""Generate the prebuilt Inter 48px ASCII bitmap atlas. Build does not need Python."""

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

parser = argparse.ArgumentParser()
parser.add_argument("font", type=Path, help="Inter TrueType font")
parser.add_argument("output", type=Path, nargs="?", default=Path("src/font.h"))
args = parser.parse_args()
font_size = 48
font = ImageFont.truetype(str(args.font), font_size)
data = bytearray()
metrics = []
for codepoint in range(32, 127):
    letter = chr(codepoint)
    left, top, right, bottom = font.getbbox(letter, anchor="ls")
    width, height = right - left, bottom - top
    metrics.append((len(data), left, top, width, height, round(font.getlength(letter) * 64)))
    if not width or not height:
        continue
    glyph = Image.new("L", (width, height))
    ImageDraw.Draw(glyph).text((-left, -top), letter, 255, font, anchor="ls")
    pixels = glyph.tobytes()
    for y in range(height):
        row = pixels[y * width:(y + 1) * width]
        for x in range(0, width, 2):
            high = (row[x] + 8) // 17
            low = (row[x + 1] + 8) // 17 if x + 1 < width else 0
            data.append(high << 4 | low)

ascent, descent = font.getmetrics()
with args.output.open("w") as file:
    file.write("/* Generated Inter ASCII atlas. See licenses/Inter-OFL.txt. */\n")
    file.write(f"#define FONT_EM {font_size}\n#define FONT_ASCENT {ascent}\n#define FONT_DESCENT {descent}\n")
    file.write("typedef struct {\n"
               "    unsigned short offset;\n"
               "    signed char left, top;\n"
               "    unsigned char width, height;\n"
               "    unsigned short advance;\n"
               "} Glyph;\n\n")
    file.write("static const Glyph glyphs[] = {\n")
    for metric in metrics:
        file.write("    { " + ", ".join(map(str, metric)) + " },\n")
    file.write("};\n\nstatic const unsigned char glyph_alpha[] = {\n")
    for offset in range(0, len(data), 16):
        file.write("    " + ", ".join(f"0x{byte:02x}" for byte in data[offset:offset + 16]) + ",\n")
    file.write("};\n")
