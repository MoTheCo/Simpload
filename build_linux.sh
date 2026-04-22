#!/bin/bash

echo "== YouTube Downloader Build Script (Linux) =="

# 1. Venv
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# 2. Deps
echo "Prüfe Werkzeuge..."
pip install pyinstaller kivymd kivy yt-dlp

# 3. Bereinigen
rm -rf build dist

# 4. Build
echo "Baue Linux-Binary..."
# Hinweis: Unter Linux nutzt man : als Trenner bei --add-data
pyinstaller --noconfirm --onefile --windowed \
    --name "YouTubeDownloader" \
    --icon "assets/icon.png" \
    --add-data "fonts/Playball.ttf:fonts" \
    --add-data "assets/icon.png:assets" \
    --collect-all kivymd \
    --collect-all yt_dlp \
    main.py

echo "=============================================="
echo "✓ Erfolg! Binary ist in dist/YouTubeDownloader"
echo "Stelle sicher, dass 'zenity' auf dem Zielsystem installiert ist."
echo "=============================================="
