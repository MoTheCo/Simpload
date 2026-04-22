@echo off
echo == YouTube Downloader Build Script (Windows) ==

:: 1. Virtuelle Umgebung prüfen
if exist .venv (
    echo [INFO] Nutze virtuelle Umgebung
    call .venv\Scripts\activate
)

:: 2. Abhängigkeiten
echo [INFO] Pruefe Werkzeuge...
pip install pyinstaller kivymd kivy yt-dlp

:: 3. Bereinigen
echo [INFO] Bereinige alte Dateien...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

:: 4. Bauen
:: --onedir: Erstellt einen Ordner (schnellerer Start)
echo [INFO] Starte Build...
pyinstaller --noconfirm --onedir --windowed ^
    --name "YouTubeDownloader" ^
    --icon "assets/icon.png" ^
    --add-data "fonts/Playball.ttf;fonts" ^
    --add-data "assets/icon.png;assets" ^
    --collect-all kivymd ^
    --collect-all yt_dlp ^
    --hidden-import plyer.platforms.win.filechooser ^
    main.py

echo ==============================================
echo [SUCCESS] Fertig! Die App liegt in dist/YouTubeDownloader/
echo ==============================================
pause
