#!/usr/bin/env python3
import argparse
import binascii
import json
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import uuid
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
USB = ROOT / "THENGAKOLA_USB"
ESP_TYPE = uuid.UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")
SECTOR = 512
FIRST = 2048
ESP_SECTORS = 180000
DISK_SECTORS = 192000


def create_gpt(path):
    entries = bytearray(128 * 128)
    struct.pack_into("<16s16sQQQ", entries, 0, ESP_TYPE.bytes_le, uuid.uuid4().bytes_le,
                     FIRST, FIRST + ESP_SECTORS - 1, 0)
    name = "Thengakola".encode("utf-16-le")
    entries[56:56 + len(name)] = name
    disk_id = uuid.uuid4().bytes_le
    entries_crc = binascii.crc32(entries)

    def header(position, other, table):
        data = bytearray(struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92, 0, 0,
                                     position, other, 34, DISK_SECTORS - 34, disk_id,
                                     table, 128, 128, entries_crc))
        struct.pack_into("<I", data, 16, binascii.crc32(data))
        return data.ljust(SECTOR, b"\0")

    mbr = bytearray(SECTOR)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\x00\x02\x00", 0xEE,
                     b"\xff\xff\xff", 1, DISK_SECTORS - 1)
    mbr[510:512] = b"\x55\xaa"
    backup_table = DISK_SECTORS - 33
    with path.open("wb") as disk:
        disk.truncate(DISK_SECTORS * SECTOR)
        disk.write(mbr)
        disk.write(header(1, DISK_SECTORS - 1, 2))
        disk.write(entries)
        disk.seek(backup_table * SECTOR)
        disk.write(entries)
        disk.write(header(DISK_SECTORS - 1, 1, backup_table))


def create_usb(path, bundle, mformat, mcopy):
    create_gpt(path)
    partition = f"{path}@@{FIRST * SECTOR}"
    subprocess.run([mformat, "-i", partition, "-T", str(ESP_SECTORS), "-F", "::"], check=True)
    sources = [str(bundle / path) for path in ("EFI", "assets", "config", "README.txt")]
    subprocess.run([mcopy, "-i", partition, "-s", *sources, "::"], check=True)


class Monitor:
    def __init__(self, path, process):
        self.events = []
        self.connection = socket.socket(socket.AF_UNIX)
        self.connection.settimeout(6)
        until = time.monotonic() + 10
        while True:
            try:
                self.connection.connect(str(path))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if process.poll() is not None or time.monotonic() >= until:
                    raise RuntimeError("QEMU did not open its monitor socket")
                time.sleep(0.1)
        self.stream = self.connection.makefile("rb")
        self.read()
        self.call("qmp_capabilities")

    def read(self):
        data = self.stream.readline()
        if not data:
            raise RuntimeError("QEMU closed its monitor connection")
        return json.loads(data)

    def call(self, command, **arguments):
        message = {"execute": command, "arguments": arguments}
        self.connection.sendall(json.dumps(message).encode("ascii") + b"\n")
        while True:
            response = self.read()
            if "event" in response:
                self.events.append(response)
            elif "error" in response:
                raise RuntimeError(response["error"]["desc"])
            elif "return" in response:
                return response["return"]

    def close(self):
        self.stream.close()
        self.connection.close()


def rgb_frame(path):
    signature, dimensions, depth, pixels = path.read_bytes().split(b"\n", 3)
    width, height = map(int, dimensions.split())
    if signature != b"P6" or depth != b"255" or len(pixels) != width * height * 3:
        raise ValueError("Unexpected framebuffer format from QEMU")
    return width, height, pixels


def has_color(frame):
    width, height, pixels = frame
    colorful = 0
    for y in range(height // 4, height * 3 // 4, 4):
        for x in range(width // 4, width * 3 // 4, 4):
            offset = (y * width + x) * 3
            channels = pixels[offset:offset + 3]
            colorful += max(channels) - min(channels) > 24
    return colorful >= 60


def region_signature(frame, top, bottom):
    width, height, pixels = frame
    signature = 0
    for y in range(height * top // 100, height * bottom // 100, 2):
        start = (y * width + width // 8) * 3
        end = (y * width + width * 7 // 8) * 3
        signature = binascii.crc32(pixels[start:end], signature)
    return signature


def write_png(path, frame):
    width, height, pixels = frame
    stride = width * 3
    rows = b"".join(b"\0" + pixels[offset:offset + stride] for offset in range(0, len(pixels), stride))

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", binascii.crc32(name + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def run(args, directory):
    disk = directory / "usb.img"
    variables = directory / "vars.fd"
    monitor_path = directory / "monitor.sock"
    screenshot = directory / "frame.ppm"
    create_usb(disk, args.bundle, args.mformat, args.mcopy)
    shutil.copyfile(args.vars, variables)
    command = [args.qemu, "-machine", "q35,accel=tcg", "-m", "256", "-nic", "none", "-display", "none",
               "-serial", "none", "-no-reboot", "-no-shutdown", "-qmp", f"unix:{monitor_path},server=on,wait=off",
               "-drive", f"if=pflash,format=raw,readonly=on,file={args.code.resolve()}",
               "-drive", f"if=pflash,format=raw,file={variables}", "-device", "qemu-xhci,id=usb",
               "-drive", f"if=none,id=stick,format=raw,readonly=on,file={disk}",
               "-device", "usb-storage,bus=usb.0,drive=stick,removable=on,bootindex=1"]
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        monitor = None
        try:
            monitor = Monitor(monitor_path, process)
            until = time.monotonic() + args.timeout
            latest = None
            entrance_frames = set()
            message_frames = set()
            first_visible = None
            last_change = None
            last_signature = None
            while time.monotonic() < until:
                monitor.call("screendump", filename=str(screenshot))
                now = time.monotonic()
                resets = [event for event in monitor.events if event.get("data", {}).get("reason") == "guest-reset"]
                if resets:
                    if latest is None or len(entrance_frames) < 2:
                        raise RuntimeError("Guest reset before showing a changing splash entrance")
                    if len(message_frames) < 3:
                        raise RuntimeError("Guest reset before showing a changing message")
                    # Polling observes changes after they happen. Leave margin for screendump latency.
                    hold = now - last_change
                    if hold < 2.5:
                        raise RuntimeError(f"Guest reset after only {hold:.2f}s of the final screen")
                    write_png(args.screenshot, latest)
                    print(f"Verified GPT/FAT32 USB boot, {len(entrance_frames)} entrance frames, "
                          f"{len(message_frames)} message frames, {hold:.2f}s final hold, "
                          "and automatic guest reset without keyboard input.")
                    print(f"Screenshot saved to {args.screenshot}")
                    return
                frame = rgb_frame(screenshot)
                pixels = frame[2]
                if pixels.count(0) == len(pixels):
                    # The application clears the screen after the firmware's own logo.
                    latest = None
                    first_visible = None
                    entrance_frames.clear()
                    message_frames.clear()
                    last_signature = None
                    last_change = None
                elif has_color(frame):
                    if first_visible is None:
                        first_visible = now
                    elapsed = now - first_visible
                    if elapsed < 1.3:
                        entrance_frames.add(region_signature(frame, 15, 65))
                    if elapsed >= 1.5:
                        message_frames.add(region_signature(frame, 66, 90))
                    signature = binascii.crc32(pixels)
                    if signature != last_signature:
                        last_signature = signature
                        last_change = now
                    latest = frame
                time.sleep(0.08)
            if latest:
                write_png(args.screenshot, latest)
            raise RuntimeError("The automatic guest reset was not observed within the timeout")
        except (OSError, ValueError, RuntimeError) as error:
            log.seek(0)
            raise RuntimeError(f"{error}\n{log.read().decode(errors='replace')}") from error
        finally:
            if monitor:
                monitor.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def main():
    parser = argparse.ArgumentParser(description="Boot the original Thengakola USB bundle in QEMU/OVMF.")
    parser.add_argument("--qemu", default="qemu-system-x86_64")
    parser.add_argument("--code", type=Path, default=Path("/usr/share/OVMF/OVMF_CODE_4M.fd"))
    parser.add_argument("--vars", type=Path, default=Path("/usr/share/OVMF/OVMF_VARS_4M.fd"))
    parser.add_argument("--mformat", default="mformat")
    parser.add_argument("--mcopy", default="mcopy")
    parser.add_argument("--bundle", type=Path, default=USB)
    parser.add_argument("--screenshot", type=Path, default=ROOT / "release" / "boot-preview.png")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="thengakola-qemu-") as directory:
            run(args, Path(directory))
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"QEMU verification failed: {error}\n")


if __name__ == "__main__":
    main()
