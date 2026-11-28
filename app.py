import os
import sys
import shutil
import random
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pygame

pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

AUDIO_EXTS = (".mp3", ".wav", ".ogg")


def get_bundled_sounds_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "sounds")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")


def get_local_sounds_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), "sounds")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")


class SoundboardApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🔊 Mon Soundboard PC")
        self.geometry("760x560")
        self.minsize(550, 420)

        self.volume = 0.8
        self.sounds = {}
        self.loaded_audio = {}

        self._build_ui()
        self.load_sounds()

    def _build_ui(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 8))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_grid())

        search_entry = ctk.CTkEntry(
            top,
            textvariable=self.search_var,
            placeholder_text="🔍 Rechercher un son...",
            height=38,
            font=("Segoe UI", 14),
        )
        search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkButton(
            top, text="➕ Ajouter", width=110, height=38, command=self.add_sounds
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            top, text="🎲 Aléatoire", width=110, height=38,
            fg_color="#7c3aed", hover_color="#6d28d9", command=self.play_random
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            top, text="⏹️ Stop", width=95, height=38,
            fg_color="#dc2626", hover_color="#b91c1c", command=self.stop_all
        ).pack(side="left")

        vol_frame = ctk.CTkFrame(self, fg_color="transparent")
        vol_frame.pack(fill="x", padx=16, pady=(0, 8))

        self.vol_label = ctk.CTkLabel(vol_frame, text="🔈 Volume : 80%", width=120, anchor="w")
        self.vol_label.pack(side="left")

        vol_slider = ctk.CTkSlider(
            vol_frame, from_=0, to=1, number_of_steps=20, command=self.change_volume
        )
        vol_slider.set(self.volume)
        vol_slider.pack(side="left", fill="x", expand=True, padx=(8, 0))

        self.grid_frame = ctk.CTkScrollableFrame(self, corner_radius=12)
        self.grid_frame.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        self.grid_frame.grid_columnconfigure((0, 1, 2), weight=1)

    def load_sounds(self):
        self.sounds.clear()
        folders = [get_bundled_sounds_dir(), get_local_sounds_dir()]
        seen_folders = set()

        for folder in folders:
            if not folder or folder in seen_folders or not os.path.isdir(folder):
                continue
            seen_folders.add(folder)
            for fname in sorted(os.listdir(folder)):
                if fname.lower().endswith(AUDIO_EXTS):
                    label = os.path.splitext(fname)[0].replace("_", " ").replace("-", " ")
                    self.sounds[label] = os.path.join(folder, fname)

        self.refresh_grid()

    def refresh_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()

        query = self.search_var.get().strip().lower()
        items = [(name, path) for name, path in self.sounds.items() if query in name.lower()]

        if not items:
            ctk.CTkLabel(
                self.grid_frame,
                text="Aucun son trouvé.\nClique sur '➕ Ajouter' pour importer des fichiers .mp3, .wav ou .ogg !",
                font=("Segoe UI", 14),
                text_color="#94a3b8",
            ).grid(row=0, column=0, columnspan=3, pady=50)
            return

        for idx, (name, path) in enumerate(items):
            r, c = divmod(idx, 3)
            short_name = name if len(name) <= 22 else name[:20] + "…"
            btn = ctk.CTkButton(
                self.grid_frame,
                text=f"🔊\n{short_name}",
                height=85,
                font=("Segoe UI", 14, "bold"),
                fg_color="#1e293b",
                hover_color="#0284c7",
                border_width=2,
                border_color="#334155",
                corner_radius=14,
                command=lambda p=path: self.play_sound(p),
            )
            btn.grid(row=r, column=c, padx=8, pady=8, sticky="nsew")

    def play_sound(self, path):
        try:
            if path not in self.loaded_audio:
                self.loaded_audio[path] = pygame.mixer.Sound(path)
            snd = self.loaded_audio[path]
            snd.set_volume(self.volume)
            snd.play()
        except Exception as e:
            messagebox.showerror("Erreur audio", f"Impossible de lire ce fichier :\n{e}")

    def play_random(self):
        if self.sounds:
            self.play_sound(random.choice(list(self.sounds.values())))

    def stop_all(self):
        pygame.mixer.stop()

    def change_volume(self, value):
        self.volume = float(value)
        self.vol_label.configure(text=f"🔈 Volume : {int(self.volume * 100)}%")
        for snd in self.loaded_audio.values():
            snd.set_volume(self.volume)

    def add_sounds(self):
        files = filedialog.askopenfilenames(
            title="Choisir des effets sonores",
            filetypes=[("Fichiers audio", "*.mp3 *.wav *.ogg")],
        )
        if not files:
            return
        dest_dir = get_local_sounds_dir()
        os.makedirs(dest_dir, exist_ok=True)
        for f in files:
            shutil.copy2(f, os.path.join(dest_dir, os.path.basename(f)))
        self.load_sounds()


if __name__ == "__main__":
    app = SoundboardApp()
    app.mainloop()
