#!/usr/bin/env python3
import argparse
import struct
from pathlib import Path


def u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def verify_efi(path):
    data = path.read_bytes()
    if len(data) < 256 or data[:2] != b"MZ":
        raise ValueError("Missing PE file header")
    pe = u32(data, 0x3C)
    if pe + 24 + 112 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Invalid PE signature or optional header")
    if u16(data, pe + 4) != 0x8664:
        raise ValueError("Expected an x86-64 application")
    optional = pe + 24
    if u16(data, optional) != 0x20B or u16(data, optional + 68) != 10:
        raise ValueError("Expected a PE32+ EFI application")
    if not u32(data, optional + 16):
        raise ValueError("Missing executable entry point")
    sections = optional + u16(data, pe + 20)
    names = [data[sections + index * 40:sections + index * 40 + 8].rstrip(b"\0")
             for index in range(u16(data, pe + 6))]
    if not all(name in names for name in (b".text", b".reloc")):
        raise ValueError("Missing code or relocation section")


def verify_png(path):
    with path.open("rb") as stream:
        header = stream.read(33)
    if len(header) != 33 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError("Missing PNG image header")
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", header[16:29]
    )
    valid_depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    if not width or not height or depth not in valid_depths.get(color, ()) or compression or filtering or interlace > 1:
        raise ValueError("Invalid PNG image parameters")
    return width, height


def main():
    parser = argparse.ArgumentParser(description="Verify the Thengakola boot executable and splash image.")
    parser.add_argument("efi", type=Path)
    parser.add_argument("png", type=Path)
    args = parser.parse_args()
    try:
        verify_efi(args.efi)
        width, height = verify_png(args.png)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"Verification failed: {error}\n")
    print(f"Verified x86-64 PE32+ EFI application and {width} × {height} PNG header.")


if __name__ == "__main__":
    main()
