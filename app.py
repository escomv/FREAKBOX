import os
import sys
import json
import shutil
import random
from tkinter import filedialog, messagebox
from PIL import Image
import customtkinter as ctk
import pygame

pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
pygame.mixer.set_num_channels(32)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

AUDIO_EXTS = (".mp3", ".wav", ".ogg")

THEMES = {
    "Cyan": "#06b6d4",
    "Violet": "#a855f7",
    "Émeraude": "#10b981",
    "Gaming": "#f43f5e",
    "Or": "#f59e0b",
}

PAD_COLORS = [
    "#06b6d4", "#8b5cf6", "#ec4899", "#10b981",
    "#f59e0b", "#3b82f6", "#ef4444", "#14b8a6",
]


def get_resource_path(filename):
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def get_bundled_sounds_dir():
    return get_resource_path("sounds")


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_local_sounds_dir():
    return os.path.join(get_app_dir(), "sounds")


def get_favorites_file():
    return os.path.join(get_app_dir(), "favorites.json")


class FreakboxApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("FREAKBOX")
        self.geometry("1020x660")
        self.minsize(820, 520)
        self.configure(fg_color="#070b14")

        self.accent = THEMES["Cyan"]
        self.volume = 0.85
        self.muted = False
        self.solo_mode = False
        self.current_filter = "Tous"

        self.sounds = {}
        self.loaded_audio = {}
        self.favorites = self._load_favorites()
        self.card_widgets = {}
        self.active_channels = []

        self._set_window_icon()
        self.after(250, self._set_window_icon)

        self._build_ui()
        self._bind_shortcuts()
        self.load_sounds()
        self.after(120, self._poll_playback)

    def _set_window_icon(self):
        try:
            ico_path = get_resource_path("logo.ico")
            if os.path.exists(ico_path):
                self.iconbitmap(ico_path)
        except Exception:
            pass

    def _load_favorites(self):
        try:
            fav_path = get_favorites_file()
            if os.path.exists(fav_path):
                with open(fav_path, "r", encoding="utf-8") as f:
                    return set(json.load(f))
        except Exception:
            pass
        return set()

    def _save_favorites(self):
        try:
            with open(get_favorites_file(), "w", encoding="utf-8") as f:
                json.dump(list(self.favorites), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _build_ui(self):
        self.sidebar = ctk.CTkFrame(
            self, width=240, fg_color="#0f172a", corner_radius=18,
            border_width=1, border_color="#1e293b"
        )
        self.sidebar.pack(side="left", fill="y", padx=(14, 8), pady=14)
        self.sidebar.pack_propagate(False)

        logo_box = ctk.CTkFrame(self.sidebar, fg_color="#1e293b", corner_radius=14)
        logo_box.pack(fill="x", padx=14, pady=(16, 12))

        try:
            logo_path = get_resource_path("logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.logo_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(54, 54))
                ctk.CTkLabel(logo_box, image=self.logo_img, text="").pack(pady=(12, 2))
        except Exception:
            pass

        self.logo_title = ctk.CTkLabel(
            logo_box, text="FREAKBOX", font=("Segoe UI", 20, "bold"), text_color=self.accent
        )
        self.logo_title.pack(pady=(4, 0))
        ctk.CTkLabel(
            logo_box, text="SOUNDBOARD PC", font=("Segoe UI", 11, "bold"), text_color="#64748b"
        ).pack(pady=(0, 10))

        ctk.CTkLabel(
            self.sidebar, text="BIBLIOTHÈQUE", font=("Segoe UI", 11, "bold"),
            text_color="#64748b", anchor="w"
        ).pack(fill="x", padx=18, pady=(8, 6))

        self.nav_all_btn = ctk.CTkButton(
            self.sidebar, text="🎵  Tous les sons", anchor="w", height=40,
            corner_radius=10, font=("Segoe UI", 13, "bold"),
            command=lambda: self.set_filter("Tous")
        )
        self.nav_all_btn.pack(fill="x", padx=14, pady=4)

        self.nav_fav_btn = ctk.CTkButton(
            self.sidebar, text="⭐  Favoris", anchor="w", height=40,
            corner_radius=10, font=("Segoe UI", 13, "bold"),
            command=lambda: self.set_filter("Favoris")
        )
        self.nav_fav_btn.pack(fill="x", padx=14, pady=4)

        ctk.CTkLabel(
            self.sidebar, text="THÈME NÉON", font=("Segoe UI", 11, "bold"),
            text_color="#64748b", anchor="w"
        ).pack(fill="x", padx=18, pady=(18, 6))

        theme_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        theme_row.pack(fill="x", padx=14)
        for name, hex_col in THEMES.items():
            ctk.CTkButton(
                theme_row, text="", width=34, height=34, corner_radius=17,
                fg_color=hex_col, hover_color=hex_col, border_width=2, border_color="#0f172a",
                command=lambda c=hex_col: self.set_theme(c)
            ).pack(side="left", padx=3)

        ctk.CTkLabel(
            self.sidebar, text="CONTRÔLES", font=("Segoe UI", 11, "bold"),
            text_color="#64748b", anchor="w"
        ).pack(fill="x", padx=18, pady=(20, 6))

        self.solo_switch = ctk.CTkSwitch(
            self.sidebar, text="Mode Solo (1 son)", font=("Segoe UI", 13),
            progress_color=self.accent, command=self.toggle_solo
        )
        self.solo_switch.pack(fill="x", padx=16, pady=(4, 14))

        vol_header = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        vol_header.pack(fill="x", padx=16)
        self.vol_label = ctk.CTkLabel(
            vol_header, text="🔊 Volume : 85%", font=("Segoe UI", 12, "bold"), anchor="w"
        )
        self.vol_label.pack(side="left")

        self.mute_btn = ctk.CTkButton(
            vol_header, text="Mute", width=52, height=24, corner_radius=6,
            fg_color="#1e293b", hover_color="#334155", font=("Segoe UI", 11),
            command=self.toggle_mute
        )
        self.mute_btn.pack(side="right")

        self.vol_slider = ctk.CTkSlider(
            self.sidebar, from_=0, to=1, number_of_steps=20,
            progress_color=self.accent, button_color=self.accent,
            command=self.change_volume
        )
        self.vol_slider.set(self.volume)
        self.vol_slider.pack(fill="x", padx=16, pady=(8, 16))

        self.add_btn = ctk.CTkButton(
            self.sidebar, text="➕  Importer des sons", height=44,
            corner_radius=12, font=("Segoe UI", 13, "bold"),
            fg_color=self.accent, hover_color="#0891b2", text_color="#070b14",
            command=self.add_sounds
        )
        self.add_btn.pack(side="bottom", fill="x", padx=14, pady=16)

        main_area = ctk.CTkFrame(self, fg_color="transparent")
        main_area.pack(side="right", fill="both", expand=True, padx=(8, 14), pady=14)

        top_bar = ctk.CTkFrame(
            main_area, fg_color="#0f172a", corner_radius=16,
            border_width=1, border_color="#1e293b"
        )
        top_bar.pack(fill="x", pady=(0, 12))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_grid())

        self.search_entry = ctk.CTkEntry(
            top_bar, textvariable=self.search_var,
            placeholder_text="🔍 Rechercher un son dans FREAKBOX...",
            height=42, corner_radius=12, border_width=1, border_color="#334155",
            fg_color="#070b14", font=("Segoe UI", 14)
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=12, pady=10)

        ctk.CTkButton(
            top_bar, text="🎲 Aléatoire", width=120, height=42, corner_radius=12,
            fg_color="#6d28d9", hover_color="#5b21b6", font=("Segoe UI", 13, "bold"),
            command=self.play_random
        ).pack(side="left", padx=(0, 8), pady=10)

        ctk.CTkButton(
            top_bar, text="⏹️ STOP (Espace)", width=145, height=42, corner_radius=12,
            fg_color="#dc2626", hover_color="#b91c1c", font=("Segoe UI", 13, "bold"),
            command=self.stop_all
        ).pack(side="left", padx=(0, 12), pady=10)

        self.grid_frame = ctk.CTkScrollableFrame(
            main_area, fg_color="#0f172a", corner_radius=16,
            border_width=1, border_color="#1e293b"
        )
        self.grid_frame.pack(fill="both", expand=True)
        self.grid_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")

        self.status_bar = ctk.CTkFrame(
            main_area, height=42, fg_color="#0f172a", corner_radius=12,
            border_width=1, border_color="#1e293b"
        )
        self.status_bar.pack(fill="x", pady=(10, 0))
        self.status_bar.pack_propagate(False)

        self.status_label = ctk.CTkLabel(
            self.status_bar, text="🎧 Prêt • Touches [1-9] pour jouer • [Espace] pour stopper",
            font=("Segoe UI", 12), text_color="#94a3b8", anchor="w"
        )
        self.status_label.pack(side="left", padx=14)

        self.count_label = ctk.CTkLabel(
            self.status_bar, text="0 sons", font=("Segoe UI", 12, "bold"),
            text_color=self.accent
        )
        self.count_label.pack(side="right", padx=14)

        self._update_nav_styles()

    def _bind_shortcuts(self):
        self.bind("<Escape>", lambda e: self.focus_set())
        self.bind("<space>", self._on_space_key)
        for num in range(1, 10):
            self.bind(str(num), lambda e, idx=num - 1: self._on_number_key(idx))

    def _typing_in_search(self):
        try:
            return self.focus_get() == self.search_entry._entry
        except Exception:
            return False

    def _on_space_key(self, event):
        if not self._typing_in_search():
            self.stop_all()

    def _on_number_key(self, idx):
        if self._typing_in_search():
            return
        items = self._get_filtered_items()
        if 0 <= idx < len(items):
            _, path = items[idx]
            self.play_sound(path)

    def set_theme(self, hex_color):
        self.accent = hex_color
        self.logo_title.configure(text_color=hex_color)
        self.solo_switch.configure(progress_color=hex_color)
        self.vol_slider.configure(progress_color=hex_color, button_color=hex_color)
        self.add_btn.configure(fg_color=hex_color, hover_color=hex_color)
        self.count_label.configure(text_color=hex_color)
        self._update_nav_styles()

    def set_filter(self, mode):
        self.current_filter = mode
        self._update_nav_styles()
        self.refresh_grid()

    def _update_nav_styles(self):
        if self.current_filter == "Tous":
            self.nav_all_btn.configure(fg_color=self.accent, text_color="#070b14", hover_color=self.accent)
            self.nav_fav_btn.configure(fg_color="#1e293b", text_color="#cbd5e1", hover_color="#334155")
        else:
            self.nav_fav_btn.configure(fg_color=self.accent, text_color="#070b14", hover_color=self.accent)
            self.nav_all_btn.configure(fg_color="#1e293b", text_color="#cbd5e1", hover_color="#334155")

    def toggle_solo(self):
        self.solo_mode = bool(self.solo_switch.get())

    def toggle_mute(self):
        self.muted = not self.muted
        self.mute_btn.configure(
            fg_color="#dc2626" if self.muted else "#1e293b",
            text="Unmute" if self.muted else "Mute"
        )
        effective = 0.0 if self.muted else self.volume
        for snd in self.loaded_audio.values():
            snd.set_volume(effective)
        self.vol_label.configure(
            text="🔇 Muet" if self.muted else f"🔊 Volume : {int(self.volume * 100)}%"
        )

    def change_volume(self, value):
        self.volume = float(value)
        if not self.muted:
            self.vol_label.configure(text=f"🔊 Volume : {int(self.volume * 100)}%")
            for snd in self.loaded_audio.values():
                snd.set_volume(self.volume)

    def load_sounds(self):
        self.sounds.clear()
        folders = [get_bundled_sounds_dir(), get_local_sounds_dir()]
        seen = set()

        for folder in folders:
            if not folder or folder in seen or not os.path.isdir(folder):
                continue
            seen.add(folder)
            for fname in sorted(os.listdir(folder)):
                if fname.lower().endswith(AUDIO_EXTS):
                    label = os.path.splitext(fname)[0].replace("_", " ").replace("-", " ")
                    self.sounds[label] = os.path.join(folder, fname)

        self.count_label.configure(text=f"{len(self.sounds)} son(s)")
        self.refresh_grid()

    def _get_filtered_items(self):
        query = self.search_var.get().strip().lower()
        items = []
        for name, path in self.sounds.items():
            if self.current_filter == "Favoris" and os.path.basename(path) not in self.favorites:
                continue
            if query in name.lower():
                items.append((name, path))
        return items

    def refresh_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()
        self.card_widgets.clear()

        items = self._get_filtered_items()

        if not items:
            msg = (
                "Aucun favori pour l'instant.\nClique sur ☆ sur un son pour l'ajouter ici !"
                if self.current_filter == "Favoris"
                else "Aucun son trouvé.\nClique sur '➕ Importer des sons' à gauche pour ajouter tes MP3 / WAV !"
            )
            ctk.CTkLabel(
                self.grid_frame, text=msg, font=("Segoe UI", 15), text_color="#64748b"
            ).grid(row=0, column=0, columnspan=3, pady=70)
            return

        for idx, (name, path) in enumerate(items):
            r, c = divmod(idx, 3)
            pad_color = PAD_COLORS[idx % len(PAD_COLORS)]
            ext = os.path.splitext(path)[1].replace(".", "").upper()
            fname = os.path.basename(path)
            is_fav = fname in self.favorites
            hotkey = f"[{idx + 1}] " if idx < 9 else ""

            card = ctk.CTkFrame(
                self.grid_frame, fg_color="#111827", corner_radius=14,
                border_width=2, border_color="#1f2937"
            )
            card.grid(row=r, column=c, padx=8, pady=8, sticky="nsew")

            ctk.CTkFrame(card, height=4, fg_color=pad_color, corner_radius=2).pack(
                fill="x", padx=12, pady=(8, 4)
            )

            header = ctk.CTkFrame(card, fg_color="transparent")
            header.pack(fill="x", padx=10)

            ctk.CTkLabel(
                header, text=f"{hotkey}{ext}", font=("Segoe UI", 10, "bold"),
                text_color=pad_color
            ).pack(side="left")

            ctk.CTkButton(
                header, text="⭐" if is_fav else "☆", width=28, height=24,
                fg_color="transparent", hover_color="#1e293b",
                text_color="#facc15" if is_fav else "#64748b",
                font=("Segoe UI", 14),
                command=lambda fn=fname: self.toggle_favorite(fn)
            ).pack(side="right")

            short_name = name if len(name) <= 20 else name[:18] + "…"
            ctk.CTkButton(
                card, text=f"🔊\n{short_name}", height=74,
                fg_color="#162032", hover_color="#1e293b",
                corner_radius=10, font=("Segoe UI", 14, "bold"),
                command=lambda p=path: self.play_sound(p)
            ).pack(fill="x", padx=10, pady=(4, 6))

            status_lbl = ctk.CTkLabel(
                card, text="Prêt", font=("Segoe UI", 11), text_color="#475569"
            )
            status_lbl.pack(pady=(0, 8))

            self.card_widgets[path] = (card, status_lbl, pad_color)

    def toggle_favorite(self, filename):
        if filename in self.favorites:
            self.favorites.remove(filename)
        else:
            self.favorites.add(filename)
        self._save_favorites()
        self.refresh_grid()

    def play_sound(self, path):
        try:
            if self.solo_mode:
                self.stop_all()

            if path not in self.loaded_audio:
                self.loaded_audio[path] = pygame.mixer.Sound(path)

            snd = self.loaded_audio[path]
            snd.set_volume(0.0 if self.muted else self.volume)
            channel = snd.play()

            if channel:
                self.active_channels.append((channel, path))

            title = os.path.splitext(os.path.basename(path))[0]
            self.status_label.configure(text=f"▶ Lecture en cours : {title}", text_color="#f8fafc")

            if path in self.card_widgets:
                card, status_lbl, pad_color = self.card_widgets[path]
                card.configure(border_color=pad_color)
                status_lbl.configure(text="▶ EN LECTURE", text_color=pad_color)

        except Exception as e:
            messagebox.showerror("Erreur audio", f"Impossible de lire ce fichier :\n{e}")

    def _poll_playback(self):
        still_playing = []
        playing_paths = set()

        for ch, path in self.active_channels:
            if ch.get_busy():
                still_playing.append((ch, path))
                playing_paths.add(path)

        self.active_channels = still_playing

        for path, (card, status_lbl, _) in self.card_widgets.items():
            if path not in playing_paths:
                card.configure(border_color="#1f2937")
                status_lbl.configure(text="Prêt", text_color="#475569")

        if not playing_paths:
            self.status_label.configure(
                text="🎧 Prêt • Touches [1-9] pour jouer • [Espace] pour stopper",
                text_color="#94a3b8"
            )

        self.after(120, self._poll_playback)

    def play_random(self):
        items = self._get_filtered_items()
        if items:
            _, path = random.choice(items)
            self.play_sound(path)

    def stop_all(self):
        pygame.mixer.stop()
        self.active_channels.clear()
        for card, status_lbl, _ in self.card_widgets.values():
            card.configure(border_color="#1f2937")
            status_lbl.configure(text="Prêt", text_color="#475569")
        self.status_label.configure(
            text="⏹️ Lecture arrêtée", text_color="#94a3b8"
        )

    def add_sounds(self):
        files = filedialog.askopenfilenames(
            title="Importer des effets sonores",
            filetypes=[("Fichiers audio", "*.mp3 *.wav *.ogg")],
        )
        if not files:
            return
        dest_dir = get_local_sounds_dir()
        os.makedirs(dest_dir, exist_ok=True)
        for f in files:
            dest_path = os.path.join(dest_dir, os.path.basename(f))
            if os.path.abspath(f) != os.path.abspath(dest_path):
                shutil.copy2(f, dest_path)
        self.load_sounds()


if __name__ == "__main__":
    app = FreakboxApp()
    app.mainloop()
