# Thengakola UEFI splash

Thengakola is an x86-64 UEFI application that starts from `EFI/BOOT/BOOTX64.EFI` on a removable drive. It fades and slides a PNG from the upper-left corner into place over 1.5 seconds, types a configurable message below it, and holds the completed splash for 3 seconds before requesting a warm restart. Esc returns control to firmware.

See [the USB guide](THENGAKOLA_USB/README.txt) for preparing a FAT32 EFI System Partition, installing the bundle, choosing it from the one-time boot menu, and changing the image and timing. The included EFI application is unsigned. See [Secure Boot signing](SECURE-BOOT.md) to sign it with a certificate trusted by your firmware.

## Build

On x86-64 Debian or Ubuntu, install `build-essential`, `binutils`, and `gnu-efi` using your package manager. The build runs on x86-64 Linux with GCC and GNU binutils.

```sh
make
```

The output is `THENGAKOLA_USB/EFI/BOOT/BOOTX64.EFI`. The surrounding directories contain the image, settings, and USB guide. Copy the contents of `THENGAKOLA_USB` into the root of the USB drive's EFI System Partition.

For a custom GNU-EFI installation, set `GNU_EFI_ROOT` to its prefix. The Makefile looks under `include/efi` for headers and under `lib`, `lib64`, or `lib/x86_64-linux-gnu` for the x64 startup object, linker script, and libraries. Override `GNU_EFI_INCLUDE` or `GNU_EFI_LIB` if the installation uses other locations.

```sh
make GNU_EFI_ROOT=/path/to/gnu-efi
```

On Windows, build using an x86-64 Debian or Ubuntu WSL distribution. Hosts without an x86-64 GNU-EFI toolchain can use a Debian x86-64 VM and copy the resulting application and USB files back to the host.

## Architecture

- GNU-EFI's x86-64 entry point and relocation support load the freestanding C application. GCC compiles firmware protocol calls using the Microsoft x64 calling convention, and GNU objcopy emits a PE32+ EFI application.
- The UEFI Loaded Image and Simple File System protocols open the image and settings on the partition that launched the app. The app uses Graphics Output Protocol to draw its background, image, and text.
- The configuration parser validates timing, colors, relative image paths, and text. The bundled PNG decoder is compiled in PNG-only mode and uses pool allocation supplied by firmware. The PNG and font are used locally.
- The app requests an automatic warm restart through UEFI runtime services after the splash sequence. It uses UEFI file read operations and leaves persistent boot settings untouched.

Licenses for GNU-EFI, the font, and the PNG decoder are in `licenses/`. The font data is checked into `src/font.h`; rebuilding it is optional. `tools/generate-font.py` requires Python, Pillow, and Inter font files.

## Verify and package

```sh
make verify
make test
make package
```

These targets also require Python 3. `verify` checks the EFI executable and PNG headers. `test` exercises the configuration parser and PNG decoding on the build host. `package` creates `release/thengakola-usb.zip`, `release/thengakola-uefi-source.tar.gz`, and `release/SHA256SUMS`. The source archive preserves the USB image and configuration alongside the build sources. To verify a download, put the files in the same directory and run `sha256sum -c SHA256SUMS`.

## Boot in a VM

Use x86-64 QEMU, OVMF firmware, and mtools to construct and boot a disposable virtual USB drive. On Debian or Ubuntu, the packages are `qemu-system-x86`, `ovmf`, and `mtools`. The test script boots the supplied configuration, captures the image and text animation, and verifies that the guest requests a reset after holding the completed splash.

```sh
python3 tools/test-qemu.py --screenshot release/boot-preview.png
```

The script uses `/usr/share/OVMF/OVMF_CODE_4M.fd` and `/usr/share/OVMF/OVMF_VARS_4M.fd` by default. Specify `--code` and `--vars` if your distribution uses different OVMF paths. The test runs with software CPU emulation and attaches only its temporary virtual USB disk.
