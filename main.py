import os
import sys
import multiprocessing
import platform
from pathlib import Path
import re
import json
import subprocess
import threading
import shutil

# --- KIVY CONFIG (Must be before other Kivy imports) ---
from kivy.config import Config

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Setze das Icon sofort fest, um den Kivy-Icon-Switch zu verhindern
Config.set('kivy', 'window_icon', resource_path(os.path.join('assets', 'icon.png')))
# Deaktiviere Multitouch-Emulation (verhindert rote Punkte bei Mausklicks)
Config.set('input', 'mouse', 'mouse,multitouch_on_demand')
# -------------------------------------------------------

from kivymd.app import MDApp
from kivymd.uix.screen import MDScreen
from kivymd.uix.screenmanager import MDScreenManager
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.button import MDIconButton
from kivymd.uix.textfield import MDTextField
from kivymd.uix.label import MDLabel
from kivy.uix.label import Label
from kivy.uix.button import Button as KivyButton
from kivymd.uix.card import MDCard
from kivy.uix.progressbar import ProgressBar
from kivy.uix.popup import Popup
from kivy.graphics import Color, Rectangle
from kivymd.uix.list import MDList
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.text import LabelBase
from kivy.core.clipboard import Clipboard
import yt_dlp

# Bestimme Font Pfad dynamisch
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ===== FFmpeg Check =====
def check_ffmpeg_available():
    """Check if FFmpeg is available in system PATH"""
    ffmpeg_path = shutil.which('ffmpeg')
    if not ffmpeg_path:
        # Try common Homebrew installation paths on macOS
        homebrew_paths = ['/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg']
        for path in homebrew_paths:
            if os.path.exists(path):
                ffmpeg_path = path
                break
    return ffmpeg_path

def ensure_ffmpeg_in_path():
    """Ensure FFmpeg is in PATH for yt-dlp"""
    ffmpeg_path = check_ffmpeg_available()
    if ffmpeg_path:
        ffmpeg_dir = os.path.dirname(ffmpeg_path)
        if ffmpeg_dir not in os.environ.get('PATH', ''):
            os.environ['PATH'] = ffmpeg_dir + ':' + os.environ.get('PATH', '')
    return ffmpeg_path is not None
POSSIBLE_FONTS = [
    resource_path(os.path.join('fonts', 'Playball.ttf')),
    os.path.join(BASE_DIR, 'fonts', 'Playball.ttf'),
]
FONT_PATH = None
for p in POSSIBLE_FONTS:
    if os.path.exists(p):
        FONT_PATH = p
        break

# Registriere Playball Font
try:
    if FONT_PATH:
        # Trick: Wir registrieren Playball AUCH als 'Roboto'.
        # Dadurch verwendet KivyMD Playball standardmäßig überall dort, 
        # wo es sonst Roboto nutzen würde.
        LabelBase.register(name='Playball', fn_regular=FONT_PATH)
        LabelBase.register(name='Roboto', fn_regular=FONT_PATH, fn_bold=FONT_PATH) 
        print(f"[DEBUG] Playball als Default-Font (Roboto) registriert von: {FONT_PATH}")
    else:
        print(f"[DEBUG] Keinen Font gefunden in: {POSSIBLE_FONTS}")
except Exception as e:
    print(f"[DEBUG] Fehler beim Font registrieren: {e}")

# Fenster-Einstellungen (kompaktere Größe für bessere UX)
Window.size = (500, 600)

# Design-Farben (Modern Mono & Red Style)
COLORS = {
    'bg_light': (1, 1, 1, 1),               # Weiß
    'bg_dark': (0, 0, 0, 1),                # Schwarz
    'text_main': (0.8, 0, 0, 1),            # Klassisches Rot
    'accent': (0.9, 0.1, 0.1, 1),           # Kräftiges Rot für Button
    'accent_subtle': (0.85, 0.45, 0.45, 1), # Dezent rot für Akzente
}

class DummyLogger:
    def debug(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass

# Plattform-Erkennung vereinfacht

def detect_platform(url):
    """Erkennt die Plattform basierend auf der URL"""
    if 'youtube.com' in url or 'youtu.be' in url:
        return 'youtube'
    elif 'instagram.com' in url or 'instagr.am' in url:
        return 'instagram'
    else:
        return None

def shorten_title(title, max_length=50):
    """Kürzt lange Titel ab"""
    if len(title) > max_length:
        return title[:max_length] + "..."
    return title

class MainScreen(MDScreen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.name = 'main'
        self.create_content()

    def create_content(self):
        """Erstellt die UI-Elemente für die Hauptseite"""
        colors = self.app.get_colors()
        
        # Bestehende Widgets entfernen
        self.clear_widgets()
        
        # Hintergrund über md_bg_color
        self.md_bg_color = colors['bg']

        # Hauptlayout (kompakteres Padding für weniger Scrolling)
        layout = MDBoxLayout(orientation='vertical', padding=[20, 20, 20, 20], spacing=15)
        
        # ===== HEADER MIT PLAYBALL FONT =====
        header = MDBoxLayout(size_hint_y=None, height=140, spacing=10, padding=[0, 15, 10, 5])
        
        title = Label(
            text='🎥 Simpload',
            font_size='49sp',
            font_name='Playball',
            color=colors['text'],
            size_hint_x=0.85,
            halign='left',
            valign='middle',
        )
        title.bind(size=title.setter('text_size'))
        header.add_widget(title)
        
        # Manueller Theme-Switch
        toggle_btn = MDIconButton(
            icon='theme-light-dark',
            on_release=self.app.toggle_theme,
            size_hint_x=0.08,
        )
        toggle_btn.text_color = colors['text']
        header.add_widget(toggle_btn)

        # System-Sync Button (Toggle Auto-Sync)
        sync_btn = MDIconButton(
            icon='brightness-auto' if self.app.auto_sync else 'brightness-6',
            on_release=self.app.toggle_auto_sync,
            size_hint_x=0.08,
        )
        sync_btn.text_color = colors['subtext'] if self.app.auto_sync else colors['text']
        header.add_widget(sync_btn)

        # Format Toggle Button (Video/Audio)
        self.format_btn = MDIconButton(
            icon='music-note',  # Default: Music (MP3)
            on_release=self.app.toggle_format,
            size_hint_x=0.08,
        )
        self.format_btn.text_color = colors['text']
        header.add_widget(self.format_btn)
        
        # Über uns Button
        about_btn = MDIconButton(
            icon='information-outline',
            on_release=self.app.show_about_dialog,
            size_hint_x=0.08,
        )
        about_btn.text_color = colors['text']
        header.add_widget(about_btn)
        
        layout.add_widget(header)
        
        # ===== SCROLLABLE CONTENT =====
        scroll = MDScrollView()
        content = MDBoxLayout(orientation='vertical', spacing=15, size_hint_y=None, padding=[10, 10, 10, 20])
        content.md_bg_color = colors['bg']
        content.bind(minimum_height=content.setter('height'))
        
        # ----- ORDNERAUSWAHL -----
        folder_card = MDCard(
            orientation='vertical',
            padding=[15, 12, 15, 12],
            size_hint_y=None,
            height=120,
            md_bg_color=colors['bg'],
        )
        
      
        folder_layout = MDBoxLayout(size_hint_y=None, height=50, spacing=10)
        
        self.folder_display = MDTextField(
            text=self.app.download_folder,
            hint_text='Klicke zum Ändern',
            readonly=True,
            size_hint_x=1.0
        )
        self.folder_display.bind(focus=self._on_folder_focus)
        folder_layout.add_widget(self.folder_display)
        folder_card.add_widget(folder_layout)
        content.add_widget(folder_card)
        
        # ----- YOUTUBE URL EINGABE -----
        url_card = MDCard(
            orientation='vertical',
            padding=[15, 12, 15, 12],
            size_hint_y=None,
            height=120,
            md_bg_color=colors['bg']
        )
        
       
        
        # URL-Eingabe ohne Reset-Button
        url_row = MDBoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=50,
            spacing=10,
        )
        
        self.url_input = MDTextField(
            hint_text='Klicke hier, um Link aus Zwischenablage einzufügen und herunterzuladen',
            readonly=True,
            size_hint_y=None,
            height=50
        )
        self.url_input.bind(on_touch_down=self.app.paste_and_download)
        self.url_input.bind(focus=self._on_url_focus)
        url_row.add_widget(self.url_input)
        
        url_card.add_widget(url_row)
        content.add_widget(url_card)
        
        # ----- STATUS CARD -----
        status_card = MDCard(
            orientation='vertical',
            padding=[15, 12, 15, 12],
            size_hint_y=None,
            height=130,
            md_bg_color=colors['bg']
        )
        
        self.type_label = MDLabel(
            text='Typ: (automatisch)',
            size_hint_y=None,
            height=25,
            font_size='18sp',
            font_name='Playball',
        )
        self.type_label.color = colors['subtext']
        status_card.add_widget(self.type_label)
        
        self.status_display = MDLabel(
            text='Warten auf Eingabe...',
            size_hint_y=None,
            height=35,
            font_size='22sp',
            font_name='Playball',
        )
        self.status_display.color = colors['text']
        status_card.add_widget(self.status_display)
        
        self.progress = ProgressBar(
            max=100,
            value=0,
            size_hint_y=None,
            height=10,
        )
        status_card.add_widget(self.progress)
        content.add_widget(status_card)
        
        # ----- WARTESCHLEIFE -----
        queue_card_props = {
            'orientation': 'vertical',
            'padding': [15, 12, 15, 12],
            'opacity': 1 if self.app.queue_mode else 0,
            'md_bg_color': colors['bg']
        }
        
        # Wichtig: Nur ENTWEDER size_hint_y ODER height setzen, nie beides!
        if self.app.queue_mode:
            queue_card_props['size_hint_y'] = 0.5  # 50% der Bildschirmhöhe
        else:
            queue_card_props['size_hint_y'] = None
            queue_card_props['height'] = 0  # Versteckt
            
        self.queue_card = MDCard(**queue_card_props)
        
    
        

        # Scrollbare Liste für wartende URLs
        self.queue_list = MDBoxLayout(
            orientation='vertical',
            spacing=20,
            size_hint_y=None,
            padding=[10, 10, 10, 10]
        )
        self.queue_list.bind(minimum_height=self.queue_list.setter('height'))
        
        queue_scroll = MDScrollView(
            size_hint_y=1.0,
            do_scroll_x=False,  # Nur vertikales Scrollen
            do_scroll_y=True,   # Vertikales Scrollen aktiviert
            scroll_type=['bars', 'content'],  # Zeige Scrollbar
            bar_width=10,       # Breite der Scrollbar
            bar_color=(0.7, 0.7, 0.7, 0.8),  # Graue Scrollbar
            bar_inactive_color=(0.7, 0.7, 0.7, 0.4),  # Transparenter wenn inaktiv
            smooth_scroll_end=10,  # Sanftes Scroll-Ende
        )
        queue_scroll.add_widget(self.queue_list)
        self.queue_card.add_widget(queue_scroll)
        
        content.add_widget(self.queue_card)
        
        scroll.add_widget(content)
        layout.add_widget(scroll)
        
        self.add_widget(layout)
        
        # Referenzen für die App
        self.app.status_display = self.status_display
        self.app.type_label = self.type_label
        self.app.progress = self.progress
        self.app.url_input = self.url_input
        self.app.format_btn = self.format_btn
        self.app.queue_list = self.queue_list
        self.app.queue_card = self.queue_card
        
        # Force color update twice to beat the KivyMD 2.0 theme engine
        Clock.schedule_once(lambda dt: self.app._fix_button_color(), 0.05)
        Clock.schedule_once(lambda dt: self.app._fix_button_color(), 0.2)

    def _on_url_focus(self, instance, value):
        """Verhindert den Cursor im URL-Feld"""
        if value:
            instance.focus = False

    def _on_folder_focus(self, instance, value):
        """Wird aufgerufen wenn das Ordner-Feld angeklickt wird"""
        if value: # Wenn Fokus erhalten
            instance.focus = False # Direkt wieder entfokussieren
            self.app.choose_folder(None)


class YouTubeDownloaderApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.title = "simpload"
        self.current_url = ""  # Speichert die echte URL separat vom Anzeige-Text
        
        # Pfad zum Custom Icon (Dock/Taskleiste)
        icon_path = resource_path(os.path.join('assets', 'icon.png'))
        if os.path.exists(icon_path):
            self.icon = icon_path
            
        self.theme_cls.theme_style = "Light"
        self.theme_cls.primary_palette = "Red"
        self.theme_cls.primary_hue = "500"
        self.current_theme = "Light"
        self.auto_sync = True # Standardmäßig an
        self.app_platform = platform.system() # Einmalig erkennen
        self.download_folder = str(Path.home() / 'Music')
        self.is_downloading = False
        self.download_as_video = False  # False = MP3 (Audio), True = MP4 (Video)
        self.playlist_choice = None  # 'song' or 'playlist' für einmalige Frage
        self.last_downloaded_url = None  # Zuletzt heruntergeladene URL, um Wiederholungen zu vermeiden
        
        # Queue für mehrere Songs
        self.pending_urls = []
        self.pending_titles = []
        self.processed_playlists = set()
        self.display_index = 0
        self.rotation_event = None
        self.last_touch_time = 0  # Für Doppelklick-Erkennung
        self.queue_mode = False  # Warteschleife-Modus
        
    def load_settings(self):
        """Lade Einstellungen aus settings.json"""
        settings_path = os.path.join(BASE_DIR, 'settings.json')
        if os.path.exists(settings_path):
            try:
                with open(settings_path, 'r') as f:
                    data = json.load(f)
                    self.download_folder = data.get('download_folder', self.download_folder)
                    self.auto_sync = data.get('auto_sync', True)
                    theme = data.get('theme', 'Light')
                    self.current_theme = theme
                    if theme in ['Dark', 'Light']:
                        self.theme_cls.theme_style = theme
            except:
                pass
    
    def save_settings(self):
        """Speichere Einstellungen in settings.json"""
        try:
            data = {
                'download_folder': self.download_folder,
                'theme': self.current_theme,
                'auto_sync': self.auto_sync,
            }
            settings_path = os.path.join(BASE_DIR, 'settings.json')
            with open(settings_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Fehler beim Speichern: {e}")
    
    def get_colors(self):
        """Gibt aktuelles Farbschema zurück"""
        if self.current_theme == 'Light':
            return {
                'bg': COLORS['bg_light'],
                'text': COLORS['text_main'],
                'accent': COLORS['accent'],
                'subtext': COLORS['accent_subtle']
            }
        else:
            return {
                'bg': COLORS['bg_dark'],
                'text': COLORS['accent'], # Kräftiges Rot auf Schwarz
                'accent': COLORS['accent'],
                'subtext': COLORS['accent_subtle']
            }

    def build(self):
        """Haupt-Einstiegspunkt"""
        self.icon = resource_path(os.path.join('assets', 'icon.png'))
        self.load_settings()
        
        # KivyMD Theme initialisieren
        self.theme_cls.primary_palette = "Red"
        self.theme_cls.theme_style = self.current_theme
        
        # Setze Window Clearcolor für globalen Hintergrund
        colors = self.get_colors()
        Window.clearcolor = colors['bg']
        Window.set_icon(self.icon)
        
        # Main Screen erstellen
        self.main_screen = MainScreen(self)
        
        return self.main_screen

    def on_start(self):
        """Wird aufgerufen wenn die App startet"""
        # Beim Start synchronisieren
        self.sync_with_system_theme(show_status=False)
        
        # Echtzeit-Polling für Theme
        Clock.schedule_interval(self._auto_sync_check, 0.1)
        
        # macOS Menüleiste konfigurieren
        if platform.system() == 'Darwin':
            self._setup_macos_menu()
        
        # Erneuter Fix für den Button-Bug beim allerersten Start
        Clock.schedule_once(lambda dt: self._fix_button_color(), 0.5)
    
    def _setup_macos_menu(self):
        """Konfiguriert die macOS-Menüleiste"""
        try:
            # AppleScript für macOS-Menü mit "Über Simpload"
            app_name = "Simpload"
            script = f'''
            tell application "System Events"
                tell process "{app_name}"
                    click menu item "Über {app_name}" of menu "{app_name}" of menu bar 1
                end tell
            end tell
            '''
            # Setze Callback für macOS "Über" Menü
            # Kivy hat keine direkte API, aber wir können PyObjC nutzen wenn verfügbar
            try:
                from Foundation import NSBundle  # type: ignore
                from AppKit import NSApplication, NSMenu, NSMenuItem  # type: ignore
                from PyObjCTools import AppHelper  # type: ignore
                
                app = NSApplication.sharedApplication()
                
                # Erstelle "Über" Menüpunkt
                def about_callback_(sender):
                    Clock.schedule_once(lambda dt: self.show_about_dialog(), 0)
                
                # Finde das Anwendungsmenü
                mainMenu = app.mainMenu()
                if mainMenu and mainMenu.numberOfItems() > 0:
                    appMenu = mainMenu.itemAtIndex_(0).submenu()
                    if appMenu:
                        # Suche nach "About" Item und ersetze Action
                        for i in range(appMenu.numberOfItems()):
                            item = appMenu.itemAtIndex_(i)
                            if item and "About" in str(item.title()):
                                item.setAction_("about_callback:")
                                item.setTarget_(about_callback_)
            except (ImportError, ModuleNotFoundError):
                # PyObjC nicht verfügbar - überspringe native Menü-Integration
                pass
        except Exception as e:
            print(f"[DEBUG] Fehler bei macOS Menü Setup: {e}")
    
    def _check_clipboard(self, dt):
        """Prüft die Zwischenablage automatisch auf gültige URLs"""
        try:
            clipboard_text = Clipboard.paste()
            print(f"[DEBUG] Clipboard content: '{clipboard_text}'")  # Temporäres Debug
            if clipboard_text:
                clipboard_text = clipboard_text.strip()
            
            # Leere Zwischenablage ignorieren
            if not clipboard_text:
                print("[DEBUG] Clipboard empty")
                return
            
            # Zuletzt heruntergeladene URL ignorieren, um Wiederholungen zu vermeiden
            if clipboard_text == self.last_downloaded_url:
                print(f"[DEBUG] Ignoring last downloaded URL: {clipboard_text}")
                return
            
            # Playlist-Deduplikation: Wenn es eine Playlist-URL ist, nur die Playlist-ID verarbeiten
            is_playlist = 'list=' in clipboard_text
            if is_playlist:
                import re
                match = re.search(r'list=([^&]+)', clipboard_text)
                if match:
                    list_id = match.group(1)
                    if list_id in self.processed_playlists:
                        print(f"[DEBUG] Playlist {list_id} already processed")
                        return
                    # Normalisiere die URL zur Playlist-URL
                    clipboard_text = f"https://www.youtube.com/playlist?list={list_id}"
                    self.processed_playlists.add(list_id)
                    print(f"[DEBUG] Processed new playlist: {list_id}")
            
            # Nur verarbeiten wenn es eine neue URL ist UND nicht bereits in pending_urls
            if clipboard_text not in self.pending_urls and clipboard_text != self.current_url:
                platform = detect_platform(clipboard_text)
                print(f"[DEBUG] Detected platform: {platform} for URL: {clipboard_text}")
                if platform:
                    self.pending_urls.append(clipboard_text)
                    # Titel holen und zu pending_titles hinzufügen
                    self._fetch_title_for_pending(clipboard_text, platform)
                    self._show_next_pending()
                    print(f"[DEBUG] URL added to queue: {clipboard_text}")
                else:
                    print(f"[DEBUG] No platform detected for: {clipboard_text}")
            else:
                print(f"[DEBUG] URL already in queue or current: {clipboard_text}")
                print(f"[DEBUG] Current URL: {self.current_url}")
                print(f"[DEBUG] Pending URLs: {self.pending_urls}")
        except Exception as e:
            print(f"[DEBUG] Error in _check_clipboard: {e}")
    
    def _rotate_display(self, dt):
        """Rotiert die Anzeige der Titel in der Queue"""
        if self.pending_titles:
            # Stelle sicher, dass display_index gültig ist
            if self.display_index >= len(self.pending_titles):
                self.display_index = 0
            if self.pending_titles[self.display_index] is not None:
                title = self.pending_titles[self.display_index]
                self.url_input.text = f"🎬 {shorten_title(title)}"
                self.display_index = (self.display_index + 1) % len(self.pending_titles)
    
    def _show_next_pending(self):
        """Zeigt die nächste ausstehende URL an, wenn keine aktuelle URL vorhanden ist"""
        if self.pending_urls and not self.current_url:
            # Stoppe Rotation
            if self.rotation_event:
                Clock.unschedule(self.rotation_event)
                self.rotation_event = None
            next_url = self.pending_urls[0]
            self.current_url = next_url
            platform = detect_platform(next_url)
            if platform:
                self._fetch_video_title(next_url, platform)
    
    def _fetch_title_for_pending(self, url, platform):
        """Holt den Titel für eine pending URL und fügt ihn zu pending_titles hinzu"""
        print(f"[DEBUG] Starte Titel-Abruf für: {url[:50]}...")
        
        # URL bereinigen - nur Video-ID verwenden, keine Playlist-Parameter
        clean_url = url
        if 'youtube.com' in url or 'youtu.be' in url:
            # Extrahiere nur die Video-ID
            import re
            v_match = re.search(r'[?&]v=([a-zA-Z0-9_-]+)', url)
            if v_match:
                video_id = v_match.group(1)
                clean_url = f"https://www.youtube.com/watch?v={video_id}"
                print(f"[DEBUG] URL bereinigt von {url[:50]} zu {clean_url}")
        
        def fetch_in_thread():
            print(f"[DEBUG] Thread gestartet für Titel-Abruf")
            try:
                temp_opts = {
                    'quiet': True, 
                    'no_warnings': True, 
                    'nocheckcertificate': True, 
                    'logger': DummyLogger(),
                    'extract_flat': 'in_playlist',  # Wichtig: Verhindert Playlist-Analyse
                    'skip_download': True,
                    'no_check_certificate': True,
                    'noplaylist': True,  # Nur das Video, keine Playlist
                }
                print(f"[DEBUG] yt-dlp Optionen konfiguriert")
                with yt_dlp.YoutubeDL(temp_opts) as ydl:
                    print(f"[DEBUG] Starte extract_info für: {clean_url[:50]}...")
                    info = ydl.extract_info(clean_url, download=False)
                    print(f"[DEBUG] extract_info erfolgreich")
                    title = info.get('title', 'Unbekannter Titel')
                    print(f"[DEBUG] Titel erhalten: {title}")
                    
                    # Titel hinzufügen im Main-Thread
                    Clock.schedule_once(lambda dt: self._add_title(url, title), 0)
                    print(f"[DEBUG] Clock.schedule_once aufgerufen")
            except Exception as e:
                print(f"[DEBUG] FEHLER beim Laden des Titels für {url[:50]}: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()
                Clock.schedule_once(lambda dt: self._add_title(url, "Fehler beim Laden"), 0)
        
        # In Thread ausführen
        print(f"[DEBUG] Erstelle Thread...")
        thread = threading.Thread(target=fetch_in_thread, daemon=True)
        thread.start()
        print(f"[DEBUG] Thread gestartet")
    
    def _add_title(self, url, title):
        """Fügt den Titel zur richtigen Position in pending_titles hinzu"""
        print(f"[DEBUG] _add_title aufgerufen für URL: {url[:50]}..., Titel: {title}")
        if url in self.pending_urls:
            index = self.pending_urls.index(url)
            print(f"[DEBUG] URL gefunden an Index {index}")
            if title is None:
                # Titel nicht verfügbar, entferne die URL und den Platz
                print(f"[DEBUG] Titel ist None, entferne URL")
                self.pending_urls.pop(index)
                if index < len(self.pending_titles):
                    self.pending_titles.pop(index)
                self.update_queue_list()  # Liste aktualisieren
                return
            while len(self.pending_titles) <= index:
                self.pending_titles.append(None)
            self.pending_titles[index] = title
            print(f"[DEBUG] Titel hinzugefügt an Index {index}. pending_titles hat jetzt {len(self.pending_titles)} Einträge")
            self.update_queue_list()  # Liste aktualisieren nach Hinzufügen
            # Wenn alle Titel da sind und mehr als 1, starte Rotation
            if all(t is not None for t in self.pending_titles) and len(self.pending_titles) > 1 and not self.rotation_event:
                self.rotation_event = Clock.schedule_interval(self._rotate_display, 3)
        else:
            print(f"[DEBUG] URL nicht in pending_urls gefunden!")
    
    def _fetch_video_title(self, url, platform):
        """Holt den Video-Titel und zeigt ihn im Feld an"""
        # URL bereinigen - nur Video-ID verwenden, keine Playlist-Parameter
        clean_url = url
        if 'youtube.com' in url or 'youtu.be' in url:
            # Extrahiere nur die Video-ID
            import re
            v_match = re.search(r'[?&]v=([a-zA-Z0-9_-]+)', url)
            if v_match:
                video_id = v_match.group(1)
                clean_url = f"https://www.youtube.com/watch?v={video_id}"
                print(f"[DEBUG] _fetch_video_title: URL bereinigt von {url[:50]} zu {clean_url}")
        
        # Status während des Ladens
        self.url_input.text = "⏳ Lade Video-Info..."
        self.set_status('Prüfe Link...', 'loading')
        
        # In Thread ausführen um UI nicht zu blockieren
        def fetch_in_thread():
            try:
                temp_opts = {
                    'quiet': True, 
                    'no_warnings': True, 
                    'nocheckcertificate': True, 
                    'logger': DummyLogger(),
                    'noplaylist': True,  # Nur das Video, keine Playlist
                    'extract_flat': 'in_playlist',
                }
                with yt_dlp.YoutubeDL(temp_opts) as ydl:
                    info = ydl.extract_info(clean_url, download=False)
                    title = info.get('title', 'Unbekannter Titel')
                    
                    # UI-Update im Main-Thread
                    def update_ui(dt):
                        self.url_input.text = f"🎬 {shorten_title(title)}"
                        if platform == 'youtube':
                            self.set_status('✓ YouTube Video erkannt', 'success')
                        else:
                            self.set_status('✓ Instagram Video erkannt', 'success')
                    
                    Clock.schedule_once(update_ui, 0)
            except Exception as e:
                def show_error(dt):
                    self.url_input.text = url[:50] + "..." if len(url) > 50 else url
                    self.set_status('Link erkannt (Titel nicht verfügbar)', 'info')
                Clock.schedule_once(show_error, 0)
        
        thread = threading.Thread(target=fetch_in_thread, daemon=True)
        thread.start()

    def paste_and_download(self, instance, touch):
        """Bei Klick auf das Feld: Linke Maustaste = Download oder zur Warteschleife, Rechte Maustaste = Warteschleife toggle"""
        if instance.collide_point(*touch.pos):
            if touch.button == 'right':
                # Rechter Klick: Toggle Warteschleife-Modus
                self.queue_mode = not self.queue_mode
                self.url_input.readonly = True
                self.url_input.error = False
                
                # Sichtbarkeit der Warteschleife steuern
                if hasattr(self, 'queue_card') and hasattr(self, 'main_screen'):
                    if self.queue_mode:
                        # Aktiviere Warteschleife
                        self.queue_card.opacity = 1
                        # Berechne 50% der Fensterhöhe
                        target_height = Window.height * 0.5
                        self.queue_card.size_hint_y = None  # Deaktiviere size_hint
                        self.queue_card.height = target_height  # Setze explizite Höhe
                        print(f"[DEBUG] Queue aktiviert: opacity={self.queue_card.opacity}, height={self.queue_card.height}, Window.height={Window.height}")
                    else:
                        # Deaktiviere Warteschleife nur wenn keine URLs mehr da sind
                        if not self.pending_urls:
                            self.queue_card.opacity = 0
                            self.queue_card.size_hint_y = None
                            self.queue_card.height = 0
                            print(f"[DEBUG] Queue deaktiviert: opacity={self.queue_card.opacity}, height={self.queue_card.height}")
                        else:
                            # Queue bleibt sichtbar wenn noch URLs da sind
                            print(f"[DEBUG] Queue bleibt sichtbar - {len(self.pending_urls)} URLs werden verarbeitet")

                if self.queue_mode:
                    self.set_status('Warteschleife aktiviert - Links mit linker Maustaste hinzufügen', 'info')
                else:
                    self.set_status('Warteschleife deaktiviert - Downloads starten...', 'info')
                    # Wenn deaktiviert und Links vorhanden, starte Download
                    if self.pending_urls:
                        print(f"[DEBUG] Starte Queue-Download mit {len(self.pending_urls)} Links")
                        self._start_queue_download()
            elif touch.button == 'left':
                # Linker Klick: Abhängig vom Modus
                if self.queue_mode:
                    # Füge zur Warteschleife hinzu
                    try:
                        url = Clipboard.paste().strip()
                        print(f"[DEBUG] Queue-Modus: Zwischenablage hat: '{url[:100]}...'")  # Kürze lange Ausgaben
                        print(f"[DEBUG] Aktuell in pending_urls: {len(self.pending_urls)} items")
                        if url and url not in self.pending_urls:
                            platform = detect_platform(url)
                            print(f"[DEBUG] Platform erkannt: {platform}")
                            if platform:
                                self.pending_urls.append(url)
                                self.pending_titles.append(None)  # Platzhalter für Titel
                                print(f"[DEBUG] URL hinzugefügt. Neue pending_urls: {len(self.pending_urls)} items")
                                self._fetch_title_for_pending(url, platform)
                                # Zwischenablage leeren um Wiederholungen zu vermeiden
                                Clipboard.copy('')
                                self.update_queue_list()
                                self.set_status('Link zur Warteschleife hinzugefügt', 'info')
                            else:
                                self.set_status('Keine gültige URL erkannt', 'error')
                                # Zwischenablage leeren wenn ungültig
                                Clipboard.copy('')
                        else:
                            if not url:
                                self.set_status('Zwischenablage leer', 'info')
                            else:
                                self.set_status('URL bereits in Warteschleife', 'info')
                    except Exception as e:
                        print(f"[DEBUG] Fehler beim Hinzufügen: {e}")
                        self.set_status(f'Fehler beim Einfügen: {str(e)[:30]}', 'error')
                        # Zwischenablage leeren bei Fehler
                        Clipboard.copy('')
                else:
                    # Normaler Download
                    try:
                        url = Clipboard.paste().strip()
                        if url and url != self.current_url:
                            platform = detect_platform(url)
                            if platform:
                                self.current_url = url
                                self._fetch_video_title(url, platform)
                                self.start_download(None)
                            else:
                                self.set_status('Keine gültige URL erkannt', 'error')
                        else:
                            self.set_status('Keine neue URL in Zwischenablage', 'info')
                    except Exception as e:
                        self.set_status(f'Fehler beim Einfügen: {str(e)[:30]}', 'error')

    def update_queue_list(self):
        """Aktualisiert die Anzeige der Warteschleife"""
        # Safety check: Nur aktualisieren wenn queue_list existiert
        if not hasattr(self, 'queue_list') or self.queue_list is None:
            print("[DEBUG] queue_list not ready yet, skipping update")
            return
            
        self.queue_list.clear_widgets()
        colors = self.get_colors()
        print(f"[DEBUG] Updating queue list with {len(self.pending_urls)} items")
        print(f"[DEBUG] queue_list properties: spacing={self.queue_list.spacing}, size_hint_y={self.queue_list.size_hint_y}")
        if hasattr(self, 'queue_card'):
            print(f"[DEBUG] queue_card properties: opacity={self.queue_card.opacity}, size_hint_y={self.queue_card.size_hint_y}, height={self.queue_card.height}")
        
        for i, url in enumerate(self.pending_urls):
            title = self.pending_titles[i] if i < len(self.pending_titles) and self.pending_titles[i] else "Lade Titel..."
            display_title = shorten_title(title) if title != "Lade Titel..." else title
            print(f"[DEBUG] Adding item {i+1}: {display_title}")
            
            # Markiere den ersten Eintrag als "wird gerade verarbeitet" wenn Download läuft
            is_current = (i == 0 and self.is_downloading)
            
            # Label mit Card-ähnlichem Hintergrund (leicht grau für Kontrast)
            item_card = MDCard(
                orientation='horizontal',
                size_hint_y=None,
                height=60,
                padding=[15, 10, 15, 10],
                md_bg_color=(0.9, 0.95, 0.9, 1) if is_current else ((0.95, 0.95, 0.95, 1) if self.current_theme == 'Light' else (0.15, 0.15, 0.15, 1)),
                elevation=2 if is_current else 1,
                radius=[8, 8, 8, 8],
            )
            
            # Label mit besserer Formatierung
            prefix = "⏳ " if is_current else ""
            lbl = MDLabel(
                text=f"{prefix}{i+1}. {display_title}",
                font_name='Playball',
                font_size='22sp',
                halign='left',
                valign='center',
                theme_text_color='Custom',
                text_color=colors['accent'] if is_current else colors['text'],
            )
            lbl.bind(size=lbl.setter('text_size'))
            
            item_card.add_widget(lbl)
            self.queue_list.add_widget(item_card)
        print(f"[DEBUG] Queue list updated, total widgets: {len(self.queue_list.children)}")

    def _start_queue_download(self):
        """Startet den Download der gesamten Warteschleife"""
        if not self.pending_urls:
            return
        # Setze current_url auf den ersten und starte
        self.current_url = self.pending_urls[0]
        self._show_next_pending()  # Das wird den Titel holen
        # Starte den Download
        self.start_download(None)

    def _auto_sync_check(self, dt):
        """Prüft das System-Design nur wenn der User es möchte"""
        if self.auto_sync:
            self.sync_with_system_theme(show_status=False)

    def _fix_button_color(self):
        """Erzwingt die Farbe und Größe des Buttons (Workaround für KivyMD Startup Glitch)"""
        if hasattr(self, 'download_btn'):
            colors = self.get_colors()
            self.download_btn.md_bg_color = colors['accent']
            self.download_btn.text_color = (0, 0, 0, 1) # Schwarz auf Rot
            self.download_btn.width = Window.width - 60
            self.download_btn.size_hint_x = 1.0

    def toggle_theme(self, btn):
        """Manueller Wechsel"""
        self.auto_sync = False
        self.current_theme = 'Light' if self.current_theme == 'Dark' else 'Dark'
        self.apply_theme_logic()

    def toggle_auto_sync(self, btn):
        """Schaltet den automatischen System-Abgleich an/aus"""
        self.auto_sync = not self.auto_sync
        if self.auto_sync:
            self.sync_with_system_theme(show_status=True)
        else:
            self.set_status('Auto-Sync: AUS', 'info')

    def reset_url_field(self, btn=None):
        """Setzt das URL-Feld zurück - Zwischenablage bleibt erhalten für neue Erkennung"""
        # URL-Feld zurücksetzen (Zwischenablage NICHT leeren, damit neue URLs erkannt werden)
        self.current_url = ""  # Wichtig: Leeren damit die gleiche URL erneut erkannt wird
        self.url_input.text = ""
        self.url_input.hint_text = "Warte auf Link in Zwischenablage..."
        self.set_status('Feld zurückgesetzt - kopiere neue URL', 'info')
    
    def toggle_format(self, btn):
        """Wechselt zwischen Audio (MP3) und Video (MP4) Download - MDIconButton Toggle Pattern"""
        self.download_as_video = not self.download_as_video
        colors = self.get_colors()
        
        if self.download_as_video:
            # Video mode - show video icon
            self.format_btn.icon = 'video'
            self.set_status('Format: Video (MP4)', 'info')
        else:
            # Audio mode - show music icon
            self.format_btn.icon = 'music-note'
            self.set_status('Format: Musik (MP3)', 'info')
        
        self.format_btn.text_color = colors['text']
    
    def show_about_dialog(self, btn=None):
        """Zeigt den Über uns Dialog"""
        colors = self.get_colors()
        
        # Dialog-Inhalt erstellen
        dialog_content = MDBoxLayout(
            orientation='vertical',
            spacing=15,
            size_hint_y=None,
            height=240,
            padding=[20, 20, 20, 20]
        )
        
        # Hintergrund-Farbe mit Canvas setzen
        with dialog_content.canvas.before:
            Color(colors['bg'][0], colors['bg'][1], colors['bg'][2], 1.0)
            self.bg_rect_about = Rectangle(size=dialog_content.size, pos=dialog_content.pos)
        
        # Binde die Rectangle an Größen- und Positionsänderungen
        def update_bg_rect_about(*args):
            self.bg_rect_about.pos = dialog_content.pos
            self.bg_rect_about.size = dialog_content.size
        dialog_content.bind(pos=update_bg_rect_about, size=update_bg_rect_about)
        
        # Titel
        title_label = MDLabel(
            text='🎥 Simpload',
            font_name='Playball',
            font_size='28sp',
            halign='center',
            size_hint_y=None,
            height=40
        )
        title_label.color = colors['accent']
        dialog_content.add_widget(title_label)
        
        # Version und Entwickler
        info_label = MDLabel(
            text='Version 1.7\n\nEntwickelt von:\nAdam Moldovan, Manfred Schmidt',
            font_size='14sp',
            halign='center',
            size_hint_y=None,
            height=80
        )
        info_label.color = colors['text']
        dialog_content.add_widget(info_label)
        
        # Button
        button_layout = MDBoxLayout(
            size_hint_y=None,
            height=50,
            spacing=10,
            padding=[10, 10, 10, 10]
        )
        
        close_btn = KivyButton(
            text='Schließen',
            background_color=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 0.3),
            color=colors['accent'],
            size_hint=(1, 1)
        )
        button_layout.add_widget(close_btn)
        dialog_content.add_widget(button_layout)
        
        # Popup erstellen
        popup = Popup(
            title='',
            content=dialog_content,
            size_hint=(0.95, 0.75),
            background_color=(0, 0, 0, 0),
            pos_hint={'center_y': 0.5}
        )
        close_btn.on_release = popup.dismiss
        
        # Zentriere das Popup vertikal
        def center_on_open():
            popup.center_y = Window.height / 2
        
        popup.bind(on_open=lambda *args: center_on_open())
        popup.open()

    def sync_with_system_theme(self, btn=None, show_status=True):
        """Erkennt das System-Theme (macOS, Windows, Linux) ohne Lag"""
        new_theme = self.current_theme # Fallback
        
        try:
            if self.app_platform == 'Darwin': # macOS
                result = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], 
                                     capture_output=True, text=True)
                new_theme = 'Dark' if 'Dark' in result.stdout else 'Light'
                
            elif self.app_platform == 'Windows':
                import winreg 
                registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
                key = winreg.OpenKey(registry, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                new_theme = 'Light' if value == 1 else 'Dark'
                
            elif self.app_platform == 'Linux':
                result = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'], 
                                     capture_output=True, text=True)
                new_theme = 'Dark' if 'dark' in result.stdout.lower() else 'Light'

            if self.current_theme != new_theme:
                self.current_theme = new_theme
                Clock.schedule_once(lambda dt: self.apply_theme_logic())
                if show_status:
                    self.set_status(f'✓ {new_theme}-Modus erkannt', 'success')
                    
        except Exception:
            pass

    def apply_theme_logic(self):
        """Zentrale Logik für das Anwenden des aktuellen Themes"""
        self.theme_cls.theme_style = self.current_theme
        colors = self.get_colors()
        Window.clearcolor = colors['bg']
        
        # UI neu erstellen für Theme-Änderungen auf dem MainScreen
        if hasattr(self, 'main_screen'):
            self.main_screen.create_content()
        
        self.save_settings()

    def set_status(self, message, status_type='info'):
        """Update Status mit konsistenten Farben"""
        if not hasattr(self, 'status_display') or not self.status_display:
            return
            
        self.status_display.text = message
        colors = self.get_colors()
        
        if status_type == 'error':
            self.status_display.color = (1, 0.4, 0.4, 1) # Helleres Rot für Fehler
        else:
            self.status_display.color = colors['text']

    def choose_folder(self, btn):
        """Ordner auswählen (Cross-Platform)"""
        try:
            path = None
            if self.app_platform == 'Darwin': # macOS
                script = 'set theFolder to choose folder with prompt "Wähle den Download Ordner:"\nreturn POSIX path of theFolder'
                result = subprocess.run(['osascript', '-e', script], capture_output=True, text=True)
                if result.returncode == 0: path = result.stdout.strip()
                
            elif self.app_platform == 'Windows':
                script = "(New-Object -ComObject Shell.Application).BrowseForFolder(0, 'Wähle den Download Ordner:', 0, 0).Self.Path"
                result = subprocess.run(['powershell', '-Command', script], capture_output=True, text=True)
                if result.returncode == 0: path = result.stdout.strip()
                
            else: # Linux
                result = subprocess.run(['zenity', '--file-selection', '--directory', '--title=Wähle den Download Ordner'], 
                                     capture_output=True, text=True)
                if result.returncode == 0: path = result.stdout.strip()

            if path:
                self.download_folder = path
                self.main_screen.folder_display.text = path
                self.save_settings()
                self.set_status('✓ Ordner geändert', 'success')
                
        except Exception as e:
            self.set_status(f'Fehler beim Ordner-Dialog', 'error')
    
    def start_download(self, btn):
        """Download starten"""
        if self.is_downloading:
            self.set_status('Download läuft bereits!', 'error')
            return
        
        # Lade URL aus Zwischenablage wenn nicht vorhanden
        if not self.current_url:
            try:
                url = Clipboard.paste().strip()
                if url:
                    self.current_url = url
                    platform = detect_platform(url)
                    if platform:
                        # Lade Video-Titel bevor Download startet
                        self._fetch_video_title(url, platform)
                        Clock.schedule_once(lambda dt: self._start_download_now(), 1.0)
                        return
                    else:
                        self.set_status('Keine gültige URL in Zwischenablage!', 'error')
                        return
                else:
                    self.set_status('Zwischenablage ist leer!', 'error')
                    return
            except Exception as e:
                self.set_status(f'Fehler beim Lesen der Zwischenablage: {str(e)[:30]}', 'error')
                return
        
        # URL ist bereits gesetzt, starte direkten Download
        self._start_download_now()
    
    def _start_download_now(self):
        """Starte den Download mit der aktuellen URL"""
        url = self.current_url.strip()
        if not url:
            self.set_status('Keine URL eingegeben!', 'error')
            return
        
        # Plattform erkennen
        platform = detect_platform(url)
        if not platform:
            self.set_status('Keine gültige URL!', 'error')
            return
        
        # Instagram Download
        if platform == 'instagram':
            folder = os.path.join(self.download_folder, 'Instagram')
            self.type_label.text = 'Typ: Instagram Video'
            self._execute_download(url, folder, False, platform='instagram')
            return
        
        # YouTube: Prüfung auf Playlist
        if 'list=' in url or 'playlist' in url:
            if self.playlist_choice is None:
                self.show_playlist_dialog(url)
            else:
                self._on_dialog_choice(url, self.playlist_choice)
        else:
            # Normaler Download (Video oder Audio je nach Toggle)
            if self.download_as_video:
                folder = os.path.join(self.download_folder, 'Videos')
                self.type_label.text = 'Typ: Video (MP4)'
            else:
                folder = os.path.join(self.download_folder, 'Songs')
                self.type_label.text = 'Typ: Audio (MP3)'
            self._execute_download(url, folder, False, platform='youtube')

    def show_playlist_dialog(self, url):
        """Fragt den Nutzer ob Playlist oder Song heruntergeladen werden soll"""
        colors = self.get_colors()
        
        # Dialog-Inhalt erstellen
        dialog_content = MDBoxLayout(
            orientation='vertical',
            spacing=40,
            size_hint_y=None,
            height=320,
            padding=[20, 20, 20, 20]
        )
        
        # Hintergrund-Farbe mit Canvas setzen
        with dialog_content.canvas.before:
            Color(colors['bg'][0], colors['bg'][1], colors['bg'][2], 1.0)
            self.bg_rect = Rectangle(size=dialog_content.size, pos=dialog_content.pos)
        
        # Binde die Rectangle an Größen- und Positionsänderungen
        def update_bg_rect(*args):
            self.bg_rect.pos = dialog_content.pos
            self.bg_rect.size = dialog_content.size
        dialog_content.bind(pos=update_bg_rect, size=update_bg_rect)
        
        # Text
        text_label = MDLabel(
            text='Möchtest du die gesamte\nPlaylist (max. 500) oder nur\nden aktuellen Song?',
            font_size='14sp',
            halign='center',
            size_hint_y=None,
            height=60
        )
        text_label.color = colors['subtext']
        dialog_content.add_widget(text_label)
        
        # Buttons
        button_layout = MDBoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=70,
            spacing=10,
            padding=[10, 10, 10, 10]
        )
        
        song_btn = KivyButton(
            text='Nur Song',
            font_size='16sp',
            background_color=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 0.3),
            color=colors['accent'],
            size_hint=(1, 1)
        )
        
        playlist_btn = KivyButton(
            text='Ganze Playlist',
            font_size='16sp',
            background_color=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 0.3),
            color=colors['accent'],
            size_hint=(1, 1)
        )
        
        button_layout.add_widget(song_btn)
        button_layout.add_widget(playlist_btn)
        dialog_content.add_widget(button_layout)
        
        # Popup erstellen
        popup = Popup(
            title='',
            content=dialog_content,
            size_hint=(0.95, 0.75),
            background_color=(0, 0, 0, 0),
            pos_hint={'center_y': 0.5}
        )
        
        # Button-Callbacks
        song_btn.on_release = lambda: (self._on_dialog_choice(url, 'song'), popup.dismiss())
        playlist_btn.on_release = lambda: (self._on_dialog_choice(url, 'playlist'), popup.dismiss())
        
        # Zentriere das Popup vertikal
        def center_on_open():
            popup.center_y = Window.height / 2
        
        popup.bind(on_open=lambda *args: center_on_open())
        popup.open()

    def _on_dialog_choice(self, url, choice):
        """Verarbeitet die Auswahl des Nutzers"""
        self.playlist_choice = choice  # Speichere die Wahl für zukünftige Playlists
        if choice == "song":
            if self.download_as_video:
                folder = os.path.join(self.download_folder, 'Videos')
                self.type_label.text = 'Typ: Video (MP4)'
            else:
                folder = os.path.join(self.download_folder, 'Songs')
                self.type_label.text = 'Typ: Audio (MP3)'
            self._execute_download(url, folder, False, platform='youtube')
        else:
            if self.download_as_video:
                folder = os.path.join(self.download_folder, 'Video-Playlists')
                self.type_label.text = 'Typ: Video-Playlist'
            else:
                folder = os.path.join(self.download_folder, 'Playlists')
                self.type_label.text = 'Typ: Audio-Playlist'
            self._execute_download(url, folder, True, platform='youtube')

    def _execute_download(self, url, folder, is_playlist, platform='youtube'):
        """Bereitet den Thread für den Download vor"""
        self.is_downloading = True
        self.progress.value = 0
        self.set_status('Download startet...', 'loading')
        
        # Aktualisiere Queue-Liste um den aktuell verarbeiteten Link hervorzuheben
        if self.pending_urls:
            self.update_queue_list()
        
        thread = threading.Thread(
            target=self.download_worker,
            args=(url, folder, is_playlist, platform),
            daemon=True
        )
        thread.start()
    
    def download_worker(self, url, folder, is_playlist=False, platform='youtube'):
        """Führt Download aus mit yt-dlp Bibliothek (YouTube & Instagram)"""
        try:
            # Sicherstellen, dass der Ordner existiert
            if not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
            
            # FFmpeg-Pfad ermitteln (für MP3-Konvertierung kritisch)
            ffmpeg_path = check_ffmpeg_available()
            
            # macOS Pfad-Fix für ffmpeg
            extra_paths = ["/usr/local/bin", "/opt/homebrew/bin", "/opt/bin", "/usr/bin", "/bin"]
            os.environ["PATH"] = ":".join(extra_paths) + ":" + os.environ.get("PATH", "")

            # Initiale Status-Updates
            Clock.schedule_once(lambda dt: self.set_status('Vorbereitung...', 'loading'), 0)
            Clock.schedule_once(lambda dt: setattr(self.progress, 'value', 0), 0)

            songs_found = [False] # Liste für Closure-Referenz

            def progress_hook(d):
                if d['status'] == 'downloading':
                    try:
                        p = d.get('_percent_str', '0%').replace('%','').strip()
                        val = float(p)
                        # Nur bei Single-Song den Balken fein aktualisieren
                        if not is_playlist:
                            Clock.schedule_once(lambda dt: setattr(self.progress, 'value', val), 0)
                            # Bei langen Videos Status-Update alle paar %
                            if int(val) % 10 == 0:
                                text = f"Lade... {int(val)}%"
                                Clock.schedule_once(lambda dt: self.set_status(text, 'loading'), 0)
                    except: pass
                elif d['status'] == 'finished':
                    if self.download_as_video:
                        Clock.schedule_once(lambda dt: self.set_status('Verarbeite Video...', 'loading'), 0)
                    else:
                        Clock.schedule_once(lambda dt: self.set_status('Konvertiere zu MP3...', 'loading'), 0)
                    if not is_playlist:
                        Clock.schedule_once(lambda dt: setattr(self.progress, 'value', 100), 0)

            class MyLogger:
                def __init__(self, outer):
                    self.outer = outer
                    self.last_item = 0
                    self.total_items = 0
                def debug(self, msg):
                    print(f"[yt-dlp] {msg}")
                    # Playlist-Fortschritt (Item X von Y)
                    match_p = re.search(r'\[download\] Downloading item (\d+) of (\d+)', msg)
                    if match_p:
                        songs_found[0] = True
                        curr, total = int(match_p.group(1)), int(match_p.group(2))
                        self.total_items = total
                        # Zeige verbleibende Titel
                        remaining = total - curr + 1
                        prog = (curr / total) * 100
                        
                        # Aktualisiere sowohl Status als auch Type-Label für bessere Sichtbarkeit
                        text = f"Song {curr}/{total} wird geladen..."
                        type_text = f"Playlist: Song {curr} von {total}"
                        Clock.schedule_once(lambda dt: self.outer.set_status(text, 'loading'), 0)
                        Clock.schedule_once(lambda dt: setattr(self.outer.type_label, 'text', type_text), 0)
                        Clock.schedule_once(lambda dt: setattr(self.outer.progress, 'value', prog), 0)
                        self.last_item = curr
                    elif "Downloading video" in msg:
                        songs_found[0] = True

                def warning(self, msg):
                    print(f"[yt-dlp WRN] {msg}")
                def error(self, msg):
                    print(f"[yt-dlp ERR] {msg}")
                    if "Sign in to confirm you're not a bot" in msg:
                        Clock.schedule_once(lambda dt: self.outer.set_status('✗ Bot-Check!', 'error'), 0)
                    elif "Private video" in msg:
                        Clock.schedule_once(lambda dt: self.outer.set_status('✗ Privat!', 'error'), 0)
                    elif "login required" in msg.lower() or "private" in msg.lower():
                        Clock.schedule_once(lambda dt: self.outer.set_status('✗ Login erforderlich!', 'error'), 0)
                    elif "instagram" in msg.lower() and "not found" in msg.lower():
                        Clock.schedule_once(lambda dt: self.outer.set_status('✗ Instagram Post nicht gefunden!', 'error'), 0)

            # URL Reinigung
            clean_url = url
            is_podcast = False # Flag für Podcast-Ordner
            
            # Instagram-spezifische Behandlung
            if platform == 'instagram':
                Clock.schedule_once(lambda dt: self.set_status('Lade Instagram Video...', 'loading'), 0)
                
                ydl_opts = {
                    'format': 'best[ext=mp4]/best',  # Video-Format für Instagram
                    'logger': MyLogger(self),
                    'progress_hooks': [progress_hook],
                    'outtmpl': f"{folder}/%(title)s.%(ext)s",
                    'ignoreerrors': True,
                    'nocheckcertificate': True,
                    'quiet': False,
                    'no_warnings': False,
                    # Optimierungen für lange Videos (bis zu 11h)
                    'retries': 50,
                    'fragment_retries': 50,
                    'socket_timeout': 3600,  # 1 Stunde Timeout
                    'continuedl': True,  # Download fortsetzen bei Unterbrechung
                    'buffersize': 8192,  # Größerer Buffer
                    'http_chunk_size': 52428800,  # 50MB Chunks
                }
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([clean_url])
                    songs_found[0] = True
            else:
                # YouTube-Logik
                if not is_playlist and 'list=' in url:
                    if "music.youtube.com" in url:
                        url = url.replace("music.youtube.com", "www.youtube.com")
                    v_match = re.search(r'v=([a-zA-Z0-9_-]+)', url)
                    if v_match:
                        v_id = v_match.group(1)
                        clean_url = f"https://www.youtube.com/watch?v={v_id}"

                # Vorab-Check für Podcast (Dauer > 1h)
                if not is_playlist:
                    temp_opts = {'quiet': True, 'no_warnings': True, 'nocheckcertificate': True}
                    with yt_dlp.YoutubeDL(temp_opts) as ydl:
                        try:
                            info = ydl.extract_info(clean_url, download=False)
                            duration = info.get('duration', 0)
                            if duration > 3600:
                                is_podcast = True
                                Clock.schedule_once(lambda dt: setattr(self.type_label, 'text', 'Typ: Podcast (>1h)'), 0)
                            else:
                                Clock.schedule_once(lambda dt: setattr(self.type_label, 'text', 'Typ: Video/Song'), 0)
                        except: pass

                # Zielpfad anpassen: Falls Podcast, erstelle Unterordner "Podcasts"
                final_folder = folder
                if is_podcast:
                    final_folder = os.path.join(folder, "Podcasts")
                    if not os.path.exists(final_folder):
                        os.makedirs(final_folder, exist_ok=True)

                # Unterscheide zwischen Video (MP4) und Audio (MP3) Download
                if self.download_as_video:
                    # Video-Download (MP4)
                    ydl_opts = {
                        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                        'merge_output_format': 'mp4',
                        'logger': MyLogger(self),
                        'progress_hooks': [progress_hook],
                        'outtmpl': f"{final_folder}/%(playlist_title)s/%(title)s.%(ext)s" if is_playlist else f"{final_folder}/%(title)s.%(ext)s",
                        'noplaylist': not is_playlist,
                        'playlist_items': '1' if not is_playlist else None,
                        'playlistend': 500 if is_playlist else None,
                        'ignoreerrors': True,
                        'nocheckcertificate': True,
                        'quiet': False,
                        'no_warnings': False,
                        # Optimierungen für sehr lange Videos (bis zu 11h)
                        'retries': 50,
                        'fragment_retries': 50,
                        'continuedl': True,
                        'socket_timeout': 3600,  # 1 Stunde Timeout
                        'buffersize': 8192,  # Größerer Buffer
                        'http_chunk_size': 52428800,  # 50MB Chunks für schnelleren Download
                    }
                else:
                    # Audio-Download (MP3) - FFmpeg erforderlich
                    if not ffmpeg_path:
                        Clock.schedule_once(lambda dt: self.set_status('✗ FFmpeg nicht gefunden! Installiere mit: brew install ffmpeg', 'error'), 0)
                        self.is_downloading = False
                        return
                    
                    ydl_opts = {
                        'format': 'bestaudio/best',
                        'postprocessors': [{
                            'key': 'FFmpegExtractAudio',
                            'preferredcodec': 'mp3',
                            'preferredquality': '192',
                        }],
                        'ffmpeg_location': os.path.dirname(ffmpeg_path),  # Gib FFmpeg-Verzeichnis an
                        'logger': MyLogger(self),
                        'progress_hooks': [progress_hook],
                        'outtmpl': f"{final_folder}/%(playlist_title)s/%(title)s.%(ext)s" if is_playlist else f"{final_folder}/%(title)s.%(ext)s",
                        'noplaylist': not is_playlist,
                        'playlist_items': '1' if not is_playlist else None,
                        'playlistend': 500 if is_playlist else None,
                        'ignoreerrors': True,
                        'nocheckcertificate': True,
                        'quiet': False,
                        'no_warnings': False,
                        # Optimierungen für sehr lange Videos (bis zu 11h)
                        'retries': 50,
                        'fragment_retries': 50,
                        'continuedl': True,
                        'socket_timeout': 3600,  # 1 Stunde Timeout
                        'buffersize': 8192,  # Größerer Buffer
                        'http_chunk_size': 52428800,  # 50MB Chunks für schnelleren Download
                    }

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([clean_url])

            # Abschluss-Feedback
            if songs_found[0]:
                Clock.schedule_once(lambda dt: self.set_status('✓ Download erfolgreich!', 'success'), 0)
                Clock.schedule_once(lambda dt: setattr(self.progress, 'value', 100), 0)
                # Zwischenablage sofort leeren
                Clock.schedule_once(lambda dt: Clipboard.copy(''), 0)
            else:
                Clock.schedule_once(lambda dt: self.set_status('Download Erfolgreich Abgeschlossen!'), 0)
            
            # Feld leeren und nächste URL anzeigen (immer)
            Clock.schedule_once(lambda dt: self._clear_and_check_new_url(), 2.0)

        except Exception as e:
            print(f"[DEBUG] Fehler im worker: {e}")
            err_msg = f'✗ Systemfehler: {str(e)[:30]}'
            Clock.schedule_once(lambda dt: self.set_status(err_msg, 'error'), 0)
            # Feld leeren und nächste URL anzeigen
            Clock.schedule_once(lambda dt: self._clear_and_check_new_url(), 2.0)
        finally:
            self.is_downloading = False
    
    def _clear_and_check_new_url(self):
        """Leert das URL-Feld und die Zwischenablage nach erfolgreichem Download, verwaltet Queue"""
        # Zwischenablage leeren
        try:
            Clipboard.copy('')
        except:
            pass
        
        # Speichere als zuletzt heruntergeladene URL
        self.last_downloaded_url = self.current_url
        
        # Feld und URL leeren
        self.url_input.text = ""
        self.url_input.hint_text = "Klicke hier, um Link aus Zwischenablage einzufügen und herunterzuladen"
        self.current_url = ""
        
        # Queue verwalten
        if self.pending_urls:
            # Entferne den ersten (gerade heruntergeladenen)
            self.pending_urls.pop(0)
            if self.pending_titles:
                self.pending_titles.pop(0)
            self.update_queue_list()
            
            # Wenn noch mehr in der Queue, starte den nächsten
            if self.pending_urls:
                self._show_next_pending()
                self.start_download(None)  # Starte den nächsten Download
            else:
                # Queue leer, stoppe Rotation und verstecke Warteschleife
                if self.rotation_event:
                    Clock.unschedule(self.rotation_event)
                    self.rotation_event = None
                
                # Verstecke Warteschleife wenn queue_mode aus ist und Queue leer
                if not self.queue_mode and hasattr(self, 'queue_card'):
                    self.queue_card.opacity = 0
                    self.queue_card.height = 0
                    print("[DEBUG] Queue leer - Warteschleife versteckt")

if __name__ == '__main__':
    multiprocessing.freeze_support()
    YouTubeDownloaderApp().run()

