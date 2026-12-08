#!/usr/bin/env bash
set -euo pipefail
out="$1"
base="https://cdn.emulatorjs.org/4.2.3/data"
mkdir -p "$out"
for file in loader.js emulator.min.js emulator.min.css version.json cores/cores.json cores/mupen64plus_next-wasm.data cores/mupen64plus_next-legacy-wasm.data compression/extractzip.js compression/extract7z.js compression/libunrar.js compression/libunrar.wasm; do
  mkdir -p "$out/$(dirname "$file")"
  curl --fail --location --silent --show-error --retry 3 "$base/$file" -o "$out/$file.tmp"
  mv "$out/$file.tmp" "$out/$file"
done
curl --fail --location --silent --show-error --retry 3 https://raw.githubusercontent.com/EmulatorJS/EmulatorJS/v4.2.3/LICENSE -o "$out/LICENSE"
