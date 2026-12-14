THENGAKOLA USB
==============

Thengakola is a standalone splash application for x86-64 UEFI firmware. It
shows your PNG and types a message across the screen. With the supplied
settings, the screen starts black and holds for half a second. The image
then fades and slides from the upper-left corner into place over 1.5
seconds. The app types “This is thengakola....” below it, one character
every quarter second. It holds the completed splash for 3 seconds and
then automatically requests a warm restart.

The application reads its image and settings from the same USB partition
that launched it. The firmware controls which device starts after it exits
or restarts.

COPY THE BUNDLE
===============

Use a USB stick you can dedicate to Thengakola. Prepare a GPT disk with a
FAT32 EFI System Partition (ESP). If your USB already has this layout, use
its existing ESP. A 512 MiB partition is ample for the supplied files.

Copy the contents of THENGAKOLA_USB directly into the root of the FAT32
EFI System Partition. Copy the EFI, assets and config directories as well
as this README. The partition should look like this.

    EFI/BOOT/BOOTX64.EFI
    assets/thengakola.png
    config/settings.ini
    README.txt

The standard removable-media boot path is EFI/BOOT/BOOTX64.EFI. If you
see THENGAKOLA_USB/EFI/BOOT inside the USB partition, move the contents of
THENGAKOLA_USB up one level. Eject the USB after copying.

PREPARE A NEW USB STICK
=======================

Creating a new partition table removes the existing partitions and makes
their contents inaccessible. Back up the USB first. Unplug other removable
drives, then identify the USB by its model and capacity. Only proceed when
you can positively identify the USB. The examples below start with a USB
you can erase.

Windows 10 or 11
----------------

1. Open Terminal or Command Prompt as administrator. Enter `diskpart`
   and `list disk`. Use the USB's capacity to identify its disk number.
   Enter `select disk N` using that number in place of N, then enter
   `detail disk`. Verify the USB model and its existing volumes.

2. In the same DiskPart session, enter the following commands one line
   at a time after verifying the selected disk in step 1.

       clean
       convert gpt
       create partition primary size=512
       format fs=fat32 quick label=THENGAKOLA
       assign
       list volume
       exit

   `clean` erases the partition table on the selected disk. `list volume`
   shows the assigned drive letter next to the THENGAKOLA label.

3. Open that drive letter in File Explorer. Copy the bundle contents
   directly to the root and close any windows using the USB.

4. Reopen `diskpart` and use `list disk`, `select disk N`, and `detail disk`
   to identify the same USB again. Enter `list partition` and select the
   512 MiB partition with `select partition P`, replacing P with its
   partition number. Mark it as an EFI System Partition with the following
   commands.

       set id=c12a7328-f81f-11d2-ba4b-00a0c93ec93b override
       exit

   Windows may hide the drive letter after this change. Eject the USB.
   For later edits you can mount the USB's EFI partition from Linux or
   macOS. On Windows, if the partition is hidden, identify and select the
   USB disk and its 512 MiB partition again as in step 4. Temporarily set
   its type to basic data with the following DiskPart commands.

       set id=ebd0a0a2-b9e5-4433-87c0-68b6b72699c7 override
       assign
       exit

   Edit the files in File Explorer, then restore the EFI partition type
   as in step 4. The type change preserves the FAT32 files. Leave the
   partition formatted as FAT32 throughout.

Linux with GParted
------------------

1. Select the USB by model and capacity in GParted. Unmount the USB's
   existing partitions if prompted.
2. Use Device > Create Partition Table and select `gpt`. Create a new
   FAT32 partition of about 512 MiB with the label THENGAKOLA. Apply the
   operations after checking the selected drive once more.
3. Open Partition > Manage Flags for the new partition. Set `esp`.
   GParted may mark `boot` at the same time.
4. Mount the partition in your file manager or Disks, copy the bundle
   contents into its root, then eject the USB.

macOS with Disk Utility
-----------------------

1. Select View > Show All Devices. Select the physical USB by model and
   capacity, then choose Erase. Choose GUID Partition Map as the scheme
   and MS-DOS (FAT) as the format, then erase the USB.
2. In Terminal, run `diskutil list external physical` and locate the
   small `EFI` partition belonging to the USB. Use its identifier in
   `diskutil mount IDENTIFIER`. For example, `diskutil mount disk4s1`
   only applies if the USB's EFI partition actually has that identifier.
3. `diskutil info IDENTIFIER` shows the mount point. Open it in Finder
   using Go > Go to Folder, then copy the bundle contents to that
   partition's root. Eject the physical USB when finished.

START THE SPLASH
================

1. Plug the USB into a computer with 64-bit x86 UEFI firmware. Restart
   and use the device's one-time boot menu. The manufacturer's startup
   screen or documentation identifies its key, often F12, Esc, or F11.
2. Select the USB entry marked UEFI. The app displays the splash and
   runs the animation right away.
3. The app requests a warm restart automatically after the splash.
4. The one-time selection normally expires on restart and the regular
   internal boot entry resumes. If the USB starts again, remove it once
   the splash has displayed, or use the boot menu to choose the internal
   drive.

Press Esc while the splash is active to return to firmware. The app leaves the system's stored boot order untouched.

The Secure Boot USB ZIP includes a signed binary and public certificate.
The firmware must trust its certificate before it will launch. The
standard USB ZIP contains an unsigned binary. See SECURE-BOOT.md for
verification, trust, and owner-key signing instructions. On managed
hardware, ask the device administrator about trusted signing.

PERSONALIZE THE SPLASH
======================

Edit the files on the USB once it is mounted, or edit the bundle before
copying it. Replace assets/thengakola.png with your own PNG or put a
different PNG in assets and update IMAGE. Save config/settings.ini as
plain text. Enter a path under assets/ and use letters, numbers, hyphens,
underscores, and periods for the filename. Use up to 159 printable ASCII
characters for the text to display. Set TEXT= to hide the message.

    IMAGE=assets/thengakola.png
    TEXT=This is thengakola....
    CHARACTER_DELAY_MS=250
    INITIAL_DELAY_MS=500
    BACKGROUND=000000
    TEXT_COLOR=FFFFFF

IMAGE selects the image. The splash preserves its aspect ratio and fits
it within 65% of the screen's width and 60% of its height. Transparent
pixels blend into the background. The screen size comes from the current
UEFI graphics mode. Use a PNG no larger than 4096 pixels on either side,
9,437,184 total pixels, and 40 MiB on disk. A 1920×1080 PNG fits comfortably
within these limits.

TEXT is the message typed below the image. CHARACTER_DELAY_MS is the
interval between characters. INITIAL_DELAY_MS is the initial background hold.
Delays range from 0 to 60000 milliseconds. BACKGROUND and TEXT_COLOR
take six hexadecimal RGB digits.

TROUBLESHOOTING
===============

USB missing from the boot menu
    Check the GPT/FAT32 EFI partition and the exact EFI/BOOT/BOOTX64.EFI
    path. Try plugging the USB directly into another port and consult the
    device manual for its UEFI USB boot menu. This binary requires x86-64
    UEFI. Legacy BIOS, 32-bit UEFI, and ARM UEFI require a different build.

Secure Boot warning
    Check that you copied the signed BOOTX64.EFI and that your firmware
    trusts its signing certificate. See SECURE-BOOT.md.

Black screen or missing image
    Check that IMAGE points to a readable PNG on the USB and use a shorter
    initial delay to check timing. Try the bundled image and settings to
    confirm the firmware can start the app. Test in QEMU/OVMF if the
    machine lacks a working UEFI Graphics Output Protocol display.
    A missing or corrupt PNG produces a centered text-only splash.

Repeated splash after restart
    Select the OS drive in the one-time boot menu or remove the USB after
    the splash is visible. Press Esc to exit the splash.
