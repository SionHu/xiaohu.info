#!/bin/sh
# Run from a macOS checkout with Python dependencies and Apple Vision available.
set -eu
cd "$(dirname "$0")"
python plan_tray.py
python find_images.py petites-gallery.json
python tray.py
python generate.py petites.json
python compare.py petites.json
python rgb_sweep.py petites.json
python stability.py petites
for folder in ../petites ../petites/adaptive ../petites/rgb
do
    python verify.py "$folder"
done
