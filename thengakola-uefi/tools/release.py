#!/usr/bin/env python3
import argparse
import gzip
import hashlib
import tarfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
USB = ROOT / "THENGAKOLA_USB"
RELEASE = ROOT / "release"
USB_FILES = ("EFI/BOOT/BOOTX64.EFI", "assets/thengakola.png", "config/settings.ini", "README.txt")
SOURCE_FILES = ("Makefile", "README.md", "SECURE-BOOT.md",
                *(f"THENGAKOLA_USB/{path}" for path in USB_FILES if not path.endswith(".EFI")))
SOURCE_DIRS = ("src", "tools", "tests", "licenses")
SOURCE_SUFFIXES = {".c", ".h", ".py", ".md", ".txt"}


def zip_usb(path, signed=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        files = [(ROOT / "SECURE-BOOT.md", "SECURE-BOOT.md")]
        for relative in USB_FILES:
            source = signed / "BOOTX64.EFI" if signed and relative.endswith(".EFI") else USB / relative
            files.append((source, f"THENGAKOLA_USB/{relative}"))
        if signed:
            files.extend((signed / name, name) for name in ("Thengakola.cer", "Thengakola.pem"))
        files.extend((source, source.relative_to(ROOT).as_posix())
                     for source in sorted((ROOT / "licenses").glob("*.txt")))
        for source, name in files:
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def archive_source(path):
    files = [ROOT / name for name in SOURCE_FILES]
    for directory in SOURCE_DIRS:
        files.extend(path for path in (ROOT / directory).rglob("*")
                     if path.is_file() and not path.is_symlink() and path.suffix in SOURCE_SUFFIXES)
    with path.open("wb") as output, gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for source in sorted(files):
                relative = source.relative_to(ROOT)
                entry = tarfile.TarInfo(name=f"thengakola-uefi/{relative.as_posix()}")
                entry.size = source.stat().st_size
                entry.mode = 0o644
                with source.open("rb") as data:
                    archive.addfile(entry, data)


def main():
    parser = argparse.ArgumentParser(description="Package the USB and source bundles.")
    parser.add_argument("--signed-dir", type=Path, help="Directory with the signed EFI and matching public certificates")
    args = parser.parse_args()
    RELEASE.mkdir(exist_ok=True)
    usb = RELEASE / "thengakola-usb.zip"
    source = RELEASE / "thengakola-uefi-source.tar.gz"
    zip_usb(usb)
    archive_source(source)
    bundles = [usb, source]
    if args.signed_dir:
        signed_usb = RELEASE / "thengakola-usb-secure-boot.zip"
        zip_usb(signed_usb, args.signed_dir)
        bundles.append(signed_usb)
    checksums = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in bundles]
    (RELEASE / "SHA256SUMS").write_text("".join(checksums), encoding="ascii")
    print(f"Packaged {usb.relative_to(ROOT)} and {source.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
