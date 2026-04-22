#!/bin/bash

# Farben für Output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}== YouTube Downloader Build Script (macOS) ==${NC}"

# Standardarchitektur
ARCH="current"

# Parse Kommandozeilenargumente
while [[ $# -gt 0 ]]; do
    case $1 in
        --arm64|--apple-silicon)
            ARCH="arm64"
            shift
            ;;
        --x86_64|--intel)
            ARCH="x86_64"
            shift
            ;;
        --universal)
            ARCH="universal"
            shift
            ;;
        *)
            echo -e "${RED}✗ Unbekannte Option: $1${NC}"
            echo -e "${YELLOW}Verfügbare Optionen:${NC}"
            echo -e "  --arm64, --apple-silicon  : Build für Apple Silicon (ARM64)"
            echo -e "  --x86_64, --intel         : Build für Intel (x86_64)"
            echo -e "  --universal               : Universal Binary (beide Architekturen)"
            echo -e "  (keine Option)            : Build für aktuelle Architektur"
            exit 1
            ;;
    esac
done

# Informationen zur ausgewählten Architektur
echo -e "${YELLOW}Zielarchitektur: $ARCH${NC}"
CURRENT_ARCH=$(uname -m)
echo -e "${BLUE}Aktuelle Architektur: $CURRENT_ARCH${NC}"

if [ "$ARCH" = "current" ]; then
    ARCH=$CURRENT_ARCH
fi

# Bei x86_64 auf Apple Silicon Warnung
if [ "$ARCH" = "x86_64" ] && [ "$CURRENT_ARCH" = "arm64" ]; then
    echo -e "${YELLOW}⚠ Building für Intel auf Apple Silicon wird mit Rosetta2 durchgeführt${NC}"
elif [ "$ARCH" = "arm64" ] && [ "$CURRENT_ARCH" = "x86_64" ]; then
    echo -e "${RED}✗ Kann ARM64 auf Intel-Mac nicht nativ bauen${NC}"
    exit 1
fi

# 0. FFmpeg installieren (erforderlich für MP3-Konvertierung)
echo -e "${BLUE}Überprüfe FFmpeg...${NC}"
if ! command -v ffmpeg &> /dev/null; then
    echo -e "${BLUE}! FFmpeg nicht gefunden. Installiere via Homebrew...${NC}"
    if command -v brew &> /dev/null; then
        brew install ffmpeg
    else
        echo -e "${RED}✗ Homebrew nicht installiert. Bitte installiere zunächst FFmpeg:${NC}"
        echo -e "${RED}   https://ffmpeg.org/download.html${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✓ FFmpeg gefunden${NC}"
fi
if [ -d ".venv" ]; then
    echo -e "${GREEN}✓ Nutze virtuelle Umgebung (.venv)${NC}"
    source .venv/bin/activate
else
    echo -e "${BLUE}! Keine .venv gefunden, nutze System-Python${NC}"
fi

# 2. Abhängigkeiten sicherstellen
echo -e "${BLUE}Prüfe Abhängigkeiten...${NC}"
pip install -r requirements.txt pyinstaller

# 3. Alte Builds löschen
echo -e "${BLUE}Bereinige alte Builds...${NC}"
rm -rf build dist *.spec

# 4. PyInstaller ausführen
echo -e "${BLUE}Starte Export (dies kann einen Moment dauern)...${NC}"

# Architektur-spezifische PyInstaller Kommandos
if [ "$ARCH" = "universal" ]; then
    # Universal Binary (Intel + ARM64)
    pyinstaller --noconfirm --onedir --windowed \
        --name "Simpload" \
        --icon "assets/icon.png" \
        --add-data "fonts/Playball.ttf:fonts" \
        --add-data "assets/icon.png:assets" \
        --collect-all kivymd \
        --collect-all yt_dlp \
        --collect-all plyer \
        --hidden-import plyer.platforms.macosx.filechooser \
        --target-architecture universal2 \
        main.py
else
    # Single Architecture
    pyinstaller --noconfirm --onedir --windowed \
        --name "Simpload" \
        --icon "assets/icon.png" \
        --add-data "fonts/Playball.ttf:fonts" \
        --add-data "assets/icon.png:assets" \
        --collect-all kivymd \
        --collect-all yt_dlp \
        --collect-all plyer \
        --hidden-import plyer.platforms.macosx.filechooser \
        main.py
fi

if [ $? -eq 0 ]; then
    APP_PATH="dist/Simpload.app"

    if [ -d "$APP_PATH" ]; then
        echo -e "${GREEN}==============================================${NC}"
        echo -e "${GREEN}✓ Export erfolgreich!${NC}"
        echo -e "${GREEN}Die App befindet sich in: $APP_PATH${NC}"
        
        # Zeige die Architektur der erstellten App
        if command -v file &> /dev/null; then
            APP_BINARY="$APP_PATH/Contents/MacOS/Simpload"
            if [ -f "$APP_BINARY" ]; then
                BINARY_ARCH=$(file "$APP_BINARY" | grep -o "Mach-O.*")
                echo -e "${GREEN}Architektur: $BINARY_ARCH${NC}"
            fi
        fi
        
        echo -e "${GREEN}==============================================${NC}"

        open -R "$APP_PATH"
    else
        echo -e "${RED}✗ .app nicht gefunden (Build fehlgeschlagen)${NC}"
    fi
else
    echo -e "${RED}✗ Fehler beim Export${NC}"
fi
