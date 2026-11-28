import os
import sys
import json
import shutil
import random
import ctypes
from tkinter import filedialog, messagebox
from PIL import Image
import customtkinter as ctk
import pygame
from pynput import keyboard as pynput_kb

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

IGNORED_KEYS = {
    "shift", "shift_l", "shift_r",
    "ctrl", "ctrl_l", "ctrl_r",
    "alt", "alt_l", "alt_r", "alt_gr",
    "caps_lock", "num_lock", "scroll_lock",
    "cmd", "cmd_l", "cmd_r",
}

KEY_LABELS = {
    "space": "ESPACE",
    "enter": "ENTRÉE",
    "esc": "ÉCHAP",
    "tab": "TAB",
    "backspace": "RETOUR",
    "&": "1 (&)",
    "é": "2 (é)",
    '"': '3 (")',
    "'": "4 (')",
    "(": "5 (()",
    "-": "6 (-)",
    "è": "7 (è)",
    "_": "8 (_)",
    "ç": "9 (ç)",
    "à": "0 (à)",
}


def pynput_key_to_id(key):
    if hasattr(key, "name") and key.name:
        return key.name.lower()
    vk = getattr(key, "vk", None)
    if vk is not None:
        if 96 <= vk <= 105:
            return f"num_{vk - 96}"
        if 112 <= vk <= 123:
            return f"f{vk - 111}"
    ch = getattr(key, "char", None)
    if ch and ch.isprintable():
        return ch.lower()
    if vk is not None:
        return f"vk_{vk}"
    return None


def format_key(key_id):
    if not key_id:
        return "Aucune"
    k = key_id.lower()
    if k in KEY_LABELS:
        return KEY_LABELS[k]
    if k.startswith("num_"):
        return "NUM " + k[4:]
    return k.upper()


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


def get_config_file():
    return os.path.join(get_app_dir(), "config.json")


class FreakboxApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("FREAKBOX")
        self.geometry("1040x700")
        self.minsize(840, 560)
        self.configure(fg_color="#070b14")

        self.config_data = self._load_config()
        self.accent = self.config_data.get("theme", THEMES["Cyan"])
        self.favorites = set(self.config_data.get("favorites", []))
        self.keybinds = dict(self.config_data.get("keybinds", {}))
        self.stop_key = self.config_data.get("stop_key", "space")
        self.bg_hotkeys_enabled = self.config_data.get("bg_hotkeys", True)

        self.volume = 0.85
        self.muted = False
        self.solo_mode = False
        self.current_view = "Tous"

        self.sounds = {}
        self.loaded_audio = {}
        self.card_widgets = {}
        self.active_channels = []
        self.pressed_keys = set()

        self.capture_callback = None
        self.capture_popup = None

        self._set_window_icon()
        self.after(250, self._set_window_icon)

        self._build_ui()
        self.load_sounds()
        self._start_global_listener()
        self.after(120, self._poll_playback)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _set_window_icon(self):
        try:
            ico_path = get_resource_path("logo.ico")
            if os.path.exists(ico_path):
                self.iconbitmap(ico_path)
        except Exception:
            pass

    def _load_config(self):
        try:
            cfg_path = get_config_file()
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def _save_config(self):
        try:
            data = {
                "theme": self.accent,
                "favorites": list(self.favorites),
                "keybinds": self.keybinds,
                "stop_key": self.stop_key,
                "bg_hotkeys": self.bg_hotkeys_enabled,
            }
            with open(get_config_file(), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _build_ui(self):
        # ==================== SIDEBAR GAUCHE ====================
        self.sidebar = ctk.CTkFrame(
            self, width=245, fg_color="#0f172a", corner_radius=18,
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
            logo_box, text="FREAKBOX", font=("Segoe UI", 22, "bold"), text_color=self.accent
        )
        self.logo_title.pack(pady=(4, 0))
        ctk.CTkLabel(
            logo_box, text="SOUNDBOARD PC", font=("Segoe UI", 11, "bold"), text_color="#64748b"
        ).pack(pady=(0, 10))

        ctk.CTkLabel(
            self.sidebar, text="NAVIGATION", font=("Segoe UI", 11, "bold"),
            text_color="#64748b", anchor="w"
        ).pack(fill="x", padx=18, pady=(6, 4))

        self.nav_all_btn = ctk.CTkButton(
            self.sidebar, text="🎵  Tous les sons", anchor="w", height=38,
            corner_radius=10, font=("Segoe UI", 13, "bold"),
            command=lambda: self.set_view("Tous")
        )
        self.nav_all_btn.pack(fill="x", padx=14, pady=3)

        self.nav_fav_btn = ctk.CTkButton(
            self.sidebar, text="⭐  Favoris", anchor="w", height=38,
            corner_radius=10, font=("Segoe UI", 13, "bold"),
            command=lambda: self.set_view("Favoris")
        )
        self.nav_fav_btn.pack(fill="x", padx=14, pady=3)

        self.nav_set_btn = ctk.CTkButton(
            self.sidebar, text="⚙️  Paramètres touches", anchor="w", height=38,
            corner_radius=10, font=("Segoe UI", 13, "bold"),
            command=lambda: self.set_view("Paramètres")
        )
        self.nav_set_btn.pack(fill="x", padx=14, pady=3)

        ctk.CTkLabel(
            self.sidebar, text="THÈME NÉON", font=("Segoe UI", 11, "bold"),
            text_color="#64748b", anchor="w"
        ).pack(fill="x", padx=18, pady=(14, 6))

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
        ).pack(fill="x", padx=18, pady=(14, 6))

        self.bg_switch = ctk.CTkSwitch(
            self.sidebar, text="Touches arrière-plan", font=("Segoe UI", 13),
            progress_color=self.accent, command=self.toggle_bg_hotkeys
        )
        if self.bg_hotkeys_enabled:
            self.bg_switch.select()
        self.bg_switch.pack(fill="x", padx=16, pady=(2, 8))

        self.solo_switch = ctk.CTkSwitch(
            self.sidebar, text="Mode Solo (1 son)", font=("Segoe UI", 13),
            progress_color=self.accent, command=self.toggle_solo
        )
        self.solo_switch.pack(fill="x", padx=16, pady=(2, 12))

        vol_header = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        vol_header.pack(fill="x", padx=16)
        self.vol_label = ctk.CTkLabel(
            vol_header, text="🔊 Volume : 85%", font=("Segoe UI", 12, "bold"), anchor="w"
        )
        self.vol_label.pack(side="left")

        self.mute_btn = ctk.CTkButton(
            vol_header, text="Muet", width=56, height=24, corner_radius=6,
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
        self.vol_slider.pack(fill="x", padx=16, pady=(8, 10))

        self.add_btn = ctk.CTkButton(
            self.sidebar, text="➕  Importer des sons", height=42,
            corner_radius=12, font=("Segoe UI", 13, "bold"),
            fg_color=self.accent, hover_color="#0891b2", text_color="#070b14",
            command=self.add_sounds
        )
        self.add_btn.pack(side="bottom", fill="x", padx=14, pady=14)

        # ==================== ZONE PRINCIPALE ====================
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.pack(side="right", fill="both", expand=True, padx=(8, 14), pady=14)

        top_bar = ctk.CTkFrame(
            self.main_area, fg_color="#0f172a", corner_radius=16,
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

        self.stop_btn = ctk.CTkButton(
            top_bar, text=f"⏹️ STOP ({format_key(self.stop_key)})", width=155, height=42, corner_radius=12,
            fg_color="#dc2626", hover_color="#b91c1c", font=("Segoe UI", 13, "bold"),
            command=self.stop_all
        )
        self.stop_btn.pack(side="left", padx=(0, 12), pady=10)

        self.center_container = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.center_container.pack(fill="both", expand=True)

        self.grid_frame = ctk.CTkScrollableFrame(
            self.center_container, fg_color="#0f172a", corner_radius=16,
            border_width=1, border_color="#1e293b"
        )
        self.grid_frame.pack(fill="both", expand=True)
        self.grid_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")

        self.settings_frame = ctk.CTkScrollableFrame(
            self.center_container, fg_color="#0f172a", corner_radius=16,
            border_width=1, border_color="#1e293b"
        )

        self.status_bar = ctk.CTkFrame(
            self.main_area, height=42, fg_color="#0f172a", corner_radius=12,
            border_width=1, border_color="#1e293b"
        )
        self.status_bar.pack(fill="x", pady=(10, 0))
        self.status_bar.pack_propagate(False)

        self.status_label = ctk.CTkLabel(
            self.status_bar,
            text="🎧 Prêt • Raccourcis actifs même en arrière-plan",
            font=("Segoe UI", 12), text_color="#94a3b8", anchor="w"
        )
        self.status_label.pack(side="left", padx=14)

        self.count_label = ctk.CTkLabel(
            self.status_bar, text="0 sons", font=("Segoe UI", 12, "bold"),
            text_color=self.accent
        )
        self.count_label.pack(side="right", padx=14)

        self._update_nav_styles()

    # ==================== ÉCOUTE CLAVIER EN ARRIÈRE-PLAN ====================
    def _start_global_listener(self):
        try:
            self.kb_listener = pynput_kb.Listener(
                on_press=self._on_pynput_press,
                on_release=self._on_pynput_release
            )
            self.kb_listener.daemon = True
            self.kb_listener.start()
        except Exception:
            self.kb_listener = None

    def _on_pynput_press(self, key):
        key_id = pynput_key_to_id(key)
        if not key_id or key_id in IGNORED_KEYS:
            return
        self.after(0, lambda k=key_id: self._handle_key_on_main_thread(k))

    def _on_pynput_release(self, key):
        key_id = pynput_key_to_id(key)
        if key_id:
            self.after(0, lambda k=key_id: self.pressed_keys.discard(k))

    def _is_app_focused(self):
        try:
            fg = ctypes.windll.user32.GetForegroundWindow()
            root_hwnd = ctypes.windll.user32.GetAncestor(self.winfo_id(), 2)
            return fg == root_hwnd
        except Exception:
            return False

    def _typing_in_search(self):
        try:
            return self._is_app_focused() and (self.focus_get() == self.search_entry._entry)
        except Exception:
            return False

    def _handle_key_on_main_thread(self, key_id):
        # Si on est en train de définir une nouvelle touche dans la fenêtre popup
        if self.capture_callback is not None:
            if key_id == "esc":
                self._close_capture_popup()
                return
            cb = self.capture_callback
            self._close_capture_popup()
            cb(key_id)
            return

        if key_id in self.pressed_keys:
            return
        self.pressed_keys.add(key_id)

        if self._typing_in_search():
            if key_id == "esc":
                self.focus_set()
            return

        if not self.bg_hotkeys_enabled and not self._is_app_focused():
            return

        if key_id == self.stop_key:
            self.stop_all()
            return

        for fname, bound_key in self.keybinds.items():
            if bound_key == key_id:
                for path in self.sounds.values():
                    if os.path.basename(path) == fname:
                        self.play_sound(path)
                        return

    def _on_close(self):
        try:
            if self.kb_listener:
                self.kb_listener.stop()
        except Exception:
            pass
        try:
            pygame.mixer.quit()
        except Exception:
            pass
        self.destroy()

    # ==================== CONTRÔLES & THÈMES ====================
    def set_theme(self, hex_color):
        self.accent = hex_color
        self.logo_title.configure(text_color=hex_color)
        self.bg_switch.configure(progress_color=hex_color)
        self.solo_switch.configure(progress_color=hex_color)
        self.vol_slider.configure(progress_color=hex_color, button_color=hex_color)
        self.add_btn.configure(fg_color=hex_color, hover_color=hex_color)
        self.count_label.configure(text_color=hex_color)
        self._update_nav_styles()
        self._save_config()

    def set_view(self, mode):
        self.current_view = mode
        self._update_nav_styles()
        if mode == "Paramètres":
            self.grid_frame.pack_forget()
            self.settings_frame.pack(fill="both", expand=True)
            self.refresh_settings()
        else:
            self.settings_frame.pack_forget()
            self.grid_frame.pack(fill="both", expand=True)
            self.refresh_grid()

    def _update_nav_styles(self):
        mapping = {
            "Tous": self.nav_all_btn,
            "Favoris": self.nav_fav_btn,
            "Paramètres": self.nav_set_btn,
        }
        for name, btn in mapping.items():
            if self.current_view == name:
                btn.configure(fg_color=self.accent, text_color="#070b14", hover_color=self.accent)
            else:
                btn.configure(fg_color="#1e293b", text_color="#cbd5e1", hover_color="#334155")

    def toggle_bg_hotkeys(self):
        self.bg_hotkeys_enabled = bool(self.bg_switch.get())
        self._save_config()

    def toggle_solo(self):
        self.solo_mode = bool(self.solo_switch.get())

    def toggle_mute(self):
        self.muted = not self.muted
        self.mute_btn.configure(
            fg_color="#dc2626" if self.muted else "#1e293b",
            text="Activer" if self.muted else "Muet"
        )
        effective = 0.0 if self.muted else self.volume
        for snd in self.loaded_audio.values():
            snd.set_volume(effective)
        self.vol_label.configure(
            text="🔇 Son coupé" if self.muted else f"🔊 Volume : {int(self.volume * 100)}%"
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
        if self.current_view == "Paramètres":
            self.refresh_settings()

    def _get_filtered_items(self):
        query = self.search_var.get().strip().lower()
        items = []
        for name, path in self.sounds.items():
            if self.current_view == "Favoris" and os.path.basename(path) not in self.favorites:
                continue
            if query in name.lower():
                items.append((name, path))
        return items

    # ==================== PERSONNALISATION DES TOUCHES ====================
    def _close_capture_popup(self):
        self.capture_callback = None
        if self.capture_popup is not None:
            try:
                self.capture_popup.destroy()
            except Exception:
                pass
            self.capture_popup = None

    def open_key_capture(self, title_text, on_done):
        self._close_capture_popup()
        self.capture_callback = on_done

        popup = ctk.CTkToplevel(self)
        popup.title("Personnaliser la touche")
        popup.geometry("390x195")
        popup.resizable(False, False)
        popup.configure(fg_color="#0f172a")
        popup.transient(self)
        popup.grab_set()
        popup.protocol("WM_DELETE_WINDOW", self._close_capture_popup)
        self.capture_popup = popup

        ctk.CTkLabel(
            popup, text="⌨️ Appuie sur une touche...",
            font=("Segoe UI", 18, "bold"), text_color=self.accent
        ).pack(pady=(28, 8))

        ctk.CTkLabel(
            popup, text=title_text,
            font=("Segoe UI", 13, "bold"), text_color="#e2e8f0"
        ).pack(pady=(0, 14))

        ctk.CTkLabel(
            popup, text="(Appuie sur Échap pour annuler)",
            font=("Segoe UI", 11), text_color="#64748b"
        ).pack()

    def bind_sound_key(self, filename, new_key):
        if new_key == self.stop_key:
            messagebox.showwarning(
                "Touche déjà utilisée",
                f"La touche [{format_key(new_key)}] est déjà utilisée pour STOP."
            )
            return

        for f in list(self.keybinds.keys()):
            if self.keybinds[f] == new_key:
                del self.keybinds[f]

        self.keybinds[filename] = new_key
        self._save_config()
        self.refresh_grid()
        if self.current_view == "Paramètres":
            self.refresh_settings()

    def clear_sound_key(self, filename):
        if filename in self.keybinds:
            del self.keybinds[filename]
            self._save_config()
            self.refresh_grid()
            if self.current_view == "Paramètres":
                self.refresh_settings()

    def change_stop_key(self):
        def apply_stop(ks):
            for f in list(self.keybinds.keys()):
                if self.keybinds[f] == ks:
                    del self.keybinds[f]
            self.stop_key = ks
            self.stop_btn.configure(text=f"⏹️ STOP ({format_key(ks)})")
            self._save_config()
            self.refresh_grid()
            self.refresh_settings()

        self.open_key_capture("Nouvelle touche pour : ⏹️ STOP TOUT", apply_stop)

    def auto_assign_fkeys(self):
        fkeys = [f"f{i}" for i in range(1, 13)]
        self.keybinds.clear()
        for idx, path in enumerate(self.sounds.values()):
            if idx >= len(fkeys):
                break
            self.keybinds[os.path.basename(path)] = fkeys[idx]
        self._save_config()
        self.refresh_grid()
        self.refresh_settings()

    def clear_all_keys(self):
        self.keybinds.clear()
        self._save_config()
        self.refresh_grid()
        self.refresh_settings()

    # ==================== PAGE PARAMÈTRES ====================
    def refresh_settings(self):
        for w in self.settings_frame.winfo_children():
            w.destroy()

        ctk.CTkLabel(
            self.settings_frame, text="⚙️ Paramètres des touches (fonctionne aussi en arrière-plan)",
            font=("Segoe UI", 18, "bold"), text_color="#f8fafc", anchor="w"
        ).pack(fill="x", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            self.settings_frame,
            text="Astuce : Utilise plutôt F1-F12 ou le Pavé Numérique (NUM) pour ne pas déclencher de sons quand tu écris sur Discord !",
            font=("Segoe UI", 12), text_color="#94a3b8", anchor="w"
        ).pack(fill="x", padx=20, pady=(0, 14))

        stop_card = ctk.CTkFrame(
            self.settings_frame, fg_color="#111827", corner_radius=12,
            border_width=1, border_color="#1e293b"
        )
        stop_card.pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            stop_card, text="⏹️ Touche STOP général :",
            font=("Segoe UI", 14, "bold"), text_color="#f8fafc"
        ).pack(side="left", padx=14, pady=12)

        ctk.CTkButton(
            stop_card, text=f"⌨️ {format_key(self.stop_key)}  (Modifier)",
            fg_color="#dc2626", hover_color="#b91c1c", corner_radius=8,
            font=("Segoe UI", 12, "bold"), command=self.change_stop_key
        ).pack(side="right", padx=14, pady=10)

        quick_row = ctk.CTkFrame(self.settings_frame, fg_color="transparent")
        quick_row.pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkButton(
            quick_row, text="⚡ Auto F1 → F12", height=34, corner_radius=8,
            fg_color=self.accent, hover_color=self.accent, text_color="#070b14",
            font=("Segoe UI", 12, "bold"), command=self.auto_assign_fkeys
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            quick_row, text="🗑️ Effacer toutes les touches", height=34, corner_radius=8,
            fg_color="#1e293b", hover_color="#334155", font=("Segoe UI", 12),
            command=self.clear_all_keys
        ).pack(side="left")

        if not self.sounds:
            ctk.CTkLabel(
                self.settings_frame, text="Aucun son importé pour le moment.",
                font=("Segoe UI", 14), text_color="#64748b"
            ).pack(pady=40)
            return

        for name, path in self.sounds.items():
            fname = os.path.basename(path)
            bound = self.keybinds.get(fname)

            row = ctk.CTkFrame(
                self.settings_frame, fg_color="#111827", corner_radius=10,
                border_width=1, border_color="#1e293b"
            )
            row.pack(fill="x", padx=20, pady=4)

            ctk.CTkLabel(
                row, text=f"🔊  {name}", font=("Segoe UI", 13, "bold"),
                text_color="#e2e8f0", anchor="w"
            ).pack(side="left", padx=14, pady=10)

            if bound:
                ctk.CTkButton(
                    row, text="✖️", width=34, height=30, corner_radius=8,
                    fg_color="#1e293b", hover_color="#dc2626",
                    command=lambda fn=fname: self.clear_sound_key(fn)
                ).pack(side="right", padx=(4, 12), pady=8)

            ctk.CTkButton(
                row,
                text=f"⌨️ {format_key(bound)}" if bound else "⌨️ Définir une touche",
                width=165, height=30, corner_radius=8,
                fg_color="#0284c7" if bound else "#1e293b",
                hover_color="#0369a1" if bound else "#334155",
                font=("Segoe UI", 12, "bold"),
                command=lambda fn=fname, n=name: self.open_key_capture(
                    f"Son : {n}", lambda ks, f=fn: self.bind_sound_key(f, ks)
                )
            ).pack(side="right", padx=6, pady=8)

    # ==================== GRILLE DE SONS ====================
    def refresh_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()
        self.card_widgets.clear()

        items = self._get_filtered_items()

        if not items:
            msg = (
                "Aucun favori pour l'instant.\nClique sur ☆ sur un son pour l'ajouter ici !"
                if self.current_view == "Favoris"
                else "Aucun son trouvé.\nClique sur '➕ Importer des sons' à gauche pour ajouter tes MP3 / WAV !"
            )
            ctk.CTkLabel(
                self.grid_frame, text=msg, font=("Segoe UI", 15), text_color="#64748b"
            ).grid(row=0, column=0, columnspan=3, pady=70)
            return

        for idx, (name, path) in enumerate(items):
            r, c = divmod(idx, 3)
            pad_color = PAD_COLORS[idx % len(PAD_COLORS)]
            fname = os.path.basename(path)
            is_fav = fname in self.favorites
            bound_key = self.keybinds.get(fname)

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

            key_badge_txt = f"⌨️ {format_key(bound_key)}" if bound_key else "⌨️ + Touche"
            ctk.CTkButton(
                header, text=key_badge_txt, height=22, width=74, corner_radius=6,
                fg_color="#1e293b" if bound_key else "transparent",
                hover_color="#334155",
                text_color=pad_color if bound_key else "#64748b",
                font=("Segoe UI", 10, "bold"),
                command=lambda fn=fname, n=name: self.open_key_capture(
                    f"Son : {n}", lambda ks, f=fn: self.bind_sound_key(f, ks)
                )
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
        self._save_config()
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
            etat = "actifs en arrière-plan" if self.bg_hotkeys_enabled else "fenêtre active uniquement"
            self.status_label.configure(
                text=f"🎧 Prêt • Raccourcis {etat} • STOP : [{format_key(self.stop_key)}]",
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
        self.status_label.configure(text="⏹️ Lecture arrêtée", text_color="#94a3b8")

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
