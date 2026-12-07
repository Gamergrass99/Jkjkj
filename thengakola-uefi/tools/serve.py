#!/usr/bin/env python3
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"
USB = ROOT / "THENGAKOLA_USB"
FILES = {
    "/download/thengakola-usb.zip": (RELEASE / "thengakola-usb.zip", "application/zip", True),
    "/download/thengakola-usb-secure-boot.zip": (RELEASE / "thengakola-usb-secure-boot.zip", "application/zip", True),
    "/download/thengakola-uefi-source.tar.gz": (RELEASE / "thengakola-uefi-source.tar.gz", "application/gzip", True),
    "/download/SHA256SUMS": (RELEASE / "SHA256SUMS", "text/plain; charset=utf-8", True),
    "/usb-guide.txt": (USB / "README.txt", "text/plain; charset=utf-8", False),
    "/boot-preview.png": (RELEASE / "boot-preview.png", "image/png", False),
    "/splash.png": (USB / "assets/thengakola.png", "image/png", False),
}


def download_page():
    captured = (RELEASE / "boot-preview.png").is_file()
    image = "/boot-preview.png" if captured else "/splash.png"
    alt = "Thengakola splash and typed caption running in a QEMU guest" if captured else "Colored coconut splash art"
    signed = ('<a href="/download/thengakola-usb-secure-boot.zip">Signed USB bundle</a>'
              if (RELEASE / "thengakola-usb-secure-boot.zip").is_file() else "")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Thengakola UEFI splash</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#0c0e0b;color:#f4f4eb;font:1rem/1.55 system-ui,sans-serif}}
main{{width:min(1080px,calc(100% - 36px));margin:clamp(24px,8vw,100px) auto;display:grid;gap:clamp(24px,6vw,64px);grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));align-items:center}}
h1{{font-size:clamp(2.6rem,8vw,5.6rem);line-height:.95;letter-spacing:-.055em;margin:0 0 20px}}
p{{color:#d0d4c8;max-width:35em;margin:0 0 20px}}a{{color:#dcf1b9}}a:focus-visible{{outline:3px solid #f2f9e5;outline-offset:4px}}
nav{{display:flex;gap:14px 18px;flex-wrap:wrap;align-items:center;margin:28px 0 18px}}.primary{{text-decoration:none;background:#d8f2ad;border-radius:9px;color:#18250d;padding:12px 16px;font-weight:700}}
figure{{margin:0;background:#000;border:1px solid #393f32;border-radius:16px;overflow:hidden;display:grid;place-items:center;aspect-ratio:4/3}}
img{{width:100%;height:100%;max-height:620px;object-fit:contain}}
</style></head><body>
<main>
<div><h1>Thengakola</h1><p>A custom boot splash for x86-64 UEFI. The USB bundle includes the EFI application, coconut artwork, settings, and setup guide.</p>
<nav aria-label="Downloads"><a class="primary" href="/download/thengakola-usb.zip">Download USB bundle</a>
{signed}<a href="/download/thengakola-uefi-source.tar.gz">Source code</a></nav>
<a href="/usb-guide.txt">USB setup guide</a> · <a href="/download/SHA256SUMS">SHA-256 checksums</a>
</div><figure><img src="{image}" alt="{alt}"></figure>
</main></body></html>""".encode()


class Handler(BaseHTTPRequestHandler):
    def respond(self, send_body):
        path = urlsplit(self.path).path
        if path == "/":
            body, media_type, download = download_page(), "text/html; charset=utf-8", None
        elif path in FILES and FILES[path][0].is_file():
            file, media_type, attachment = FILES[path]
            body, download = file.read_bytes(), file.name if attachment else None
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def do_GET(self):
        self.respond(True)

    def do_HEAD(self):
        self.respond(False)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3000"))
    print(f"Serving Thengakola UEFI downloads on port {port}", flush=True)
    with ThreadingHTTPServer(("0.0.0.0", port), Handler) as server:
        server.serve_forever()
