import os
import random
from pathlib import Path
from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.clock import Clock
from kivy.properties import StringProperty, NumericProperty, BooleanProperty

try:
    from mutagen.easyid3 import EasyID3
    from mutagen.mp3 import MP3
    MUTAGEN_AVAILABLE = True
except ImportError:
    MUTAGEN_AVAILABLE = False


class Song:
    def __init__(self, path):
        self.path = str(path)
        self.title = Path(path).stem
        self.artist = "Video/Audio Local"
        self.duration = 0
        self.load_metadata()

    def load_metadata(self):
        if not MUTAGEN_AVAILABLE:
            return
        try:
            if self.path.lower().endswith('.mp3'):
                audio = MP3(self.path, ID3=EasyID3)
                self.title = audio.get('title', [self.title])[0]
                self.artist = audio.get('artist', ['Desconocido'])[0]
                self.duration = audio.info.length
        except:
            pass


class SelectableButton(Button):
    """ Botón personalizado para los elementos de la lista """
    index = NumericProperty(0)

    def on_press(self):
        app = App.get_running_app()
        app.root.get_screen('main').play_index(self.index)


class PlaylistView(RecycleView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.viewclass = 'SelectableButton'
        # Usamos un BoxLayout dentro del RecycleView para listar los botones
        self.data = []
        
        # Estructura interna requerida por RecycleView en Kivy
        from kivy.uix.recycleboxlayout import RecycleBoxLayout
        layout = RecycleBoxLayout(default_size=(None, 40), default_size_hint=(1, None),
                                  size_hint_y=None, orientation='vertical', spacing=2)
        layout.bind(minimum_height=layout.setter('height'))
        self.add_widget(layout)


class RockolaScreen(Screen):
    current_song = StringProperty("Ninguna pista seleccionada")
    current_artist = StringProperty("")
    time_current = StringProperty("00:00")
    time_total = StringProperty("00:00")
    is_playing = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.playlist = []
        self.current_index = -1
        self.event_progress = None

    def show_file_chooser(self):
        content = BoxLayout(orientation='vertical', spacing=10, padding=10)
        self.file_chooser = FileChooserListView(path=os.path.expanduser("~"))
        content.add_widget(self.file_chooser)

        btn_layout = BoxLayout(size_hint_y=None, height=45, spacing=10)
        btn_select = Button(text="Cargar Esta Carpeta", background_color=(0.11, 0.69, 0.93, 1))
        btn_cancel = Button(text="Cancelar")
        btn_layout.add_widget(btn_select)
        btn_layout.add_widget(btn_cancel)
        content.add_widget(btn_layout)

        popup = Popup(title="Seleccionar carpeta de medios", content=content, size_hint=(0.9, 0.9))
        btn_select.bind(on_press=lambda x: self.load_folder(popup))
        btn_cancel.bind(on_press=popup.dismiss)
        popup.open()

    def load_folder(self, popup):
        folder = self.file_chooser.path
        popup.dismiss()

        # Añadimos formatos de video comunes (.mp4, .mkv, .avi) además de audio
        media_extensions = {'.mp3', '.wav', '.ogg', '.mp4', '.mkv', '.avi', '.m4a'}
        new_playlist = []

        try:
            for ext in media_extensions:
                for file in Path(folder).rglob(f"*{ext}"):
                    new_playlist.append(Song(file))
        except Exception as e:
            print(f"Error accediendo a carpetas: {e}")

        if new_playlist:
            self.playlist = new_playlist
            self.update_playlist_view()
            self.play_index(0)

    def update_playlist_view(self):
        self.ids.playlist_view.data = [
            {'text': f"  🎬 {s.title}" if s.path.lower().endswith(('.mp4', '.mkv', '.avi')) else f"  🎵 {s.artist} - {s.title}", 'index': i}
            for i, s in enumerate(self.playlist)
        ]

    def play_index(self, index):
        if not 0 <= index < len(self.playlist):
            return
        self.current_index = index
        track = self.playlist[index]

        player = self.ids.video_player
        player.state = 'stop'
        player.unload()  # Limpia el archivo anterior de la memoria
        player.source = track.path
        player.state = 'play'
        self.is_playing = True

        self.current_song = track.title
        self.current_artist = track.artist

        if self.event_progress:
            self.event_progress.cancel()
        self.event_progress = Clock.schedule_interval(self.update_progress, 0.5)

    def play_pause(self):
        player = self.ids.video_player
        if player.source == '':
            if self.playlist:
                self.play_index(0)
            return

        if player.state == 'play':
            player.state = 'pause'
            self.is_playing = False
        else:
            player.state = 'play'
            self.is_playing = True

    def stop(self):
        player = self.ids.video_player
        player.state = 'stop'
        self.is_playing = False
        self.time_current = "00:00"
        self.ids.progress_slider.value = 0
        if self.event_progress:
            self.event_progress.cancel()

    def next(self):
        if not self.playlist:
            return
        idx = (self.current_index + 1) % len(self.playlist)
        self.play_index(idx)

    def previous(self):
        if not self.playlist:
            return
        idx = (self.current_index - 1) % len(self.playlist)
        self.play_index(idx)

    def update_progress(self, dt):
        player = self.ids.video_player
        if player.duration > 0:
            # Sincronizar el Slider dinámicamente con la duración del video/audio
            self.ids.progress_slider.max = player.duration
            self.ids.progress_slider.value = player.position
            
            self.time_current = self.format_time(player.position)
            self.time_total = self.format_time(player.duration)

            # Auto-skip al terminar el archivo
            if player.position >= player.duration - 0.5:
                self.next()

    def seek(self, instance, touch):
        player = self.ids.video_player
        if player.source != '' and touch.grab_current == instance:
            # Convierte el porcentaje o valor del slider en la posición de tiempo
            player.seek(self.ids.progress_slider.value / player.duration)

    def format_time(self, seconds):
        if seconds is None or seconds < 0:
            return "00:00"
        m = int(seconds // 60)
        s = int(seconds % 60)
        return f"{m:02d}:{s:02d}"


class RockolaApp(App):
    def build(self):
        self.title = "Mi Rockola Multimedia"
        sm = ScreenManager()
        sm.add_widget(RockolaScreen(name='main'))
        return sm


if __name__ == '__main__':
    RockolaApp().run()
