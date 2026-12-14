#!/usr/bin/env python3
import argparse
import os
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EFI = ROOT / "THENGAKOLA_USB" / "EFI" / "BOOT" / "BOOTX64.EFI"


def main():
    parser = argparse.ArgumentParser(description="Sign an EFI application using the device owner's certificate.")
    parser.add_argument("--key", type=Path, required=True, help="Private key in PEM format, stored outside the source tree")
    parser.add_argument("--cert", type=Path, required=True, help="Matching public X.509 certificate in PEM format")
    parser.add_argument("--input", type=Path, default=DEFAULT_EFI, help="Unsigned EFI executable")
    parser.add_argument("--output", type=Path, required=True, help="New path for the verified signed application")
    args = parser.parse_args()

    key = args.key.resolve()
    if key.is_relative_to(ROOT):
        parser.error("Store the signing key outside the Thengakola source tree.")
    if args.output.exists() or args.output.is_symlink():
        parser.error("Choose a new output path for the signed application.")

    try:
        with tempfile.TemporaryDirectory(prefix=".thengakola-sign-", dir=args.output.parent) as directory:
            signed = Path(directory) / "BOOTX64.EFI"
            subprocess.run(["sbsign", "--key", key, "--cert", args.cert,
                            "--output", signed, args.input], check=True)
            subprocess.run(["sbverify", "--cert", args.cert, signed], check=True)
            os.link(signed, args.output)
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Signing failed: {error}\n")

    print(f"Verified and wrote {args.output}")


if __name__ == "__main__":
    main()
