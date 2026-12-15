#!/usr/bin/env bash
# Gera o plano de fundo offline. A sessão live só lê os JPEGs.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/horizonte
g++ -O3 -std=c++17 tools/horizonte.cpp -o build/horizonte/render
build/horizonte/render | ffmpeg -loglevel error -y -f rawvideo -video_size 1440x810 \
    -framerate 12 -pix_fmt rgb24 -i - -q:v 2 -pix_fmt yuvj444p -start_number 0 build/horizonte/%03d.jpg

python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZipInfo

with ZipFile("build/horizonte.zip", "w") as archive:
    for i in range(120):
        name = f"{i:03}.jpg"
        archive.writestr(ZipInfo(name), (Path("build/horizonte") / name).read_bytes())
Path("build/horizonte.zip").replace("robojon/assets/horizonte.zip")
PY
ffmpeg -loglevel error -y -framerate 12 -start_number 0 -i build/horizonte/%03d.jpg \
    -frames:v 120 -vf scale=820:-2 -c:v libwebp_anim -quality 70 -loop 0 -an docs/horizonte.webp
