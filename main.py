import json
import math
import os
import random
import sys
import tkinter as tk

# PIL Image handling for transparent PNGs and dynamic 100% background scaling
try:
    from PIL import Image, ImageTk

    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# Initialize Pygame Mixer with pre-configured audio buffer
import pygame

try:
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.mixer.init()
except Exception as err:
    print(f"[Audio Warning] Could not initialize mixer: {err}")


# --- PyInstaller & Local Folder Resource Path Resolver ---
def resource_path(relative_path):
    """Get absolute path to resource, targeting script directory directly."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)

    base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


# --- Configuration Constants ---
SPACE_SIZE = 22
DEFAULT_WIDTH = 880
DEFAULT_HEIGHT = 594
BODY_PARTS = 8
HIGH_SCORES_FILE = resource_path("highscores.json")

# ==============================================================================
# 🎯 ADJUST LOGO SIZE & MARGIN HERE:
# ==============================================================================
LOGO_TOP_MARGIN = 10       # Top margin above logo (pixels)
LOGO_MAX_HEIGHT = 200      # Height of logo (pixels)
BUTTON_GAP_FROM_LOGO = 15   # Gap between bottom of logo and first button
# ==============================================================================

# ==============================================================================
# 🖼️ BACKGROUND IMAGE PATHS:
# ==============================================================================
MENU_BG_IMAGE_PATH = resource_path("menu_bg.png")      # Line 54: Menu Background
GAME_BG_IMAGE_PATH = resource_path("game_bg.png")      # Line 55: Gameplay Background
# ==============================================================================

LOGO_IMAGE_PATH = resource_path("logo.png")
SNAKE_HEAD_IMAGE_PATH = resource_path("snake_head.png")
RAT_IMAGE_PATH = resource_path("rat.png")
FROG_IMAGE_PATH = resource_path("frog.png")

BGM_PATH = resource_path("bg_music.mp3")
EAT_SFX_PATH = resource_path("eat.wav")
BONUS_SFX_PATH = resource_path("bonus.wav")
GAMEOVER_SFX_PATH = resource_path("gameover.wav")

DIFFICULTIES = {
    "Easy": {"base_speed": 220, "decay": 1.5, "min_speed": 150},
    "Medium": {"base_speed": 150, "decay": 2.0, "min_speed": 100},
    "Hard": {"base_speed": 120, "decay": 2.5, "min_speed": 75},
}

THEMES = {
    "Light": {
        "root_bg": "#DCFCE7",
        "canvas_bg": "#DCFCE7",
        "header_fg": "#064E3B",      # Deep Dark Green
        "border_outer": "#22C55E",
        "border_inner": "#16A34A",
        "text_main": "#064E3B",
        "card_bg": "#BBF7D0",
        "btn_outline": "#15803D",
        "btn_fg": "#064E3B",
    },
    "Dark": {
        "root_bg": "#0A180D",
        "canvas_bg": "#0A180D",
        "header_fg": "#A3E635",
        "border_outer": "#064E3B",
        "border_inner": "#10B981",
        "text_main": "#38BDF8",
        "card_bg": "#1E293B",
        "btn_outline": "#38BDF8",
        "btn_fg": "#FFFFFF",
    },
}


class SnakeGame:

    def __init__(self, root):
        self.root = root
        self.root.title("Snake Game")

        self.is_fullscreen = False
        self.is_paused = False
        self.is_game_over = False
        self.in_menu = True

        # Audio Toggle Settings (Default ON)
        self.bgm_enabled = True
        self.sfx_enabled = True

        self.game_loop_id = None
        self.frog_timer_id = None

        self.score = 0
        self.high_scores = self.load_high_scores()
        self.difficulty = "Medium"
        self.current_theme = "Light"  # Default Theme set to Light
        self.direction = "right"
        self.phase = 0.0

        self.frog_coords = None
        self.frog_time_left = 0

        # Dynamic Background Image Objects
        self.raw_menu_bg = None
        self.raw_game_bg = None
        self._cached_menu_bg = None
        self._cached_game_bg = None
        self._cached_bg_size = None

        self.raw_logo_image = None
        self._scaled_logo_image = None

        # Load images & audio files
        self.load_images()
        self.load_audio()

        # Setup UI
        self.setup_ui()
        self.setup_menu_bar()
        self.bind_keys()

        # Show Main Menu on Launch
        self.show_main_menu()

    def _load_img(self, path):
        """Helper to load image using PIL or fallback to PhotoImage."""
        if not os.path.exists(path):
            return None
        try:
            if HAS_PIL:
                img = Image.open(path)
                return ImageTk.PhotoImage(img)
            else:
                return tk.PhotoImage(file=path)
        except Exception:
            try:
                return tk.PhotoImage(file=path)
            except Exception:
                return None

    def load_images(self):
        """Loads image files from exact directory with safe fallbacks."""
        if HAS_PIL:
            # Load Menu Background (Fallback to background.png if menu_bg.png not present)
            menu_path = MENU_BG_IMAGE_PATH if os.path.exists(MENU_BG_IMAGE_PATH) else resource_path("background.png")
            if os.path.exists(menu_path):
                try:
                    self.raw_menu_bg = Image.open(menu_path)
                except Exception:
                    self.raw_menu_bg = None

            # Load Gameplay Background (Fallback to background.png if game_bg.png not present)
            game_path = GAME_BG_IMAGE_PATH if os.path.exists(GAME_BG_IMAGE_PATH) else resource_path("background.png")
            if os.path.exists(game_path):
                try:
                    self.raw_game_bg = Image.open(game_path)
                except Exception:
                    self.raw_game_bg = None

            if os.path.exists(LOGO_IMAGE_PATH):
                try:
                    self.raw_logo_image = Image.open(LOGO_IMAGE_PATH)
                except Exception:
                    self.raw_logo_image = None

        self.menu_bg_image = self._load_img(MENU_BG_IMAGE_PATH) or self._load_img(resource_path("background.png"))
        self.game_bg_image = self._load_img(GAME_BG_IMAGE_PATH) or self._load_img(resource_path("background.png"))
        self.logo_image = self._load_img(LOGO_IMAGE_PATH)
        self.head_image = self._load_img(SNAKE_HEAD_IMAGE_PATH)
        self.rat_image = self._load_img(RAT_IMAGE_PATH)
        self.frog_image = self._load_img(FROG_IMAGE_PATH)

    def load_audio(self):
        """Loads audio files and sets individual volume levels."""
        self.eat_sfx = None
        self.bonus_sfx = None
        self.gameover_sfx = None
        self.bgm_loaded = False

        bg_file = BGM_PATH
        if not os.path.exists(bg_file) and os.path.exists(resource_path("bg.mp3")):
            bg_file = resource_path("bg.mp3")

        if os.path.exists(bg_file):
            try:
                pygame.mixer.music.load(bg_file)
                # 🎵 LINE 163: BACKGROUND MUSIC VOLUME (0.0 = 0% to 1.0 = 100%)
                pygame.mixer.music.set_volume(0.4)
                self.bgm_loaded = True
            except Exception as e:
                print(f"[Audio Error] Could not load background music: {e}")

        if os.path.exists(EAT_SFX_PATH):
            try:
                self.eat_sfx = pygame.mixer.Sound(EAT_SFX_PATH)
                # 🔊 LINE 170: EAT SOUND EFFECT VOLUME (0.0 = 0% to 1.0 = 100%)
                self.eat_sfx.set_volume(1.0)
            except Exception:
                pass

        if os.path.exists(BONUS_SFX_PATH):
            try:
                self.bonus_sfx = pygame.mixer.Sound(BONUS_SFX_PATH)
                # 🔊 LINE 176: BONUS FROG SOUND EFFECT VOLUME (0.0 = 0% to 1.0 = 100%)
                self.bonus_sfx.set_volume(1.0)
            except Exception:
                pass

        if os.path.exists(GAMEOVER_SFX_PATH):
            try:
                self.gameover_sfx = pygame.mixer.Sound(GAMEOVER_SFX_PATH)
                # 🔊 LINE 182: GAME OVER SOUND EFFECT VOLUME (0.0 = 0% to 1.0 = 100%)
                self.gameover_sfx.set_volume(1.0)
            except Exception:
                pass

    def play_sfx(self, sfx_object):
        """Plays sound effect only if SFX is enabled in settings."""
        if self.sfx_enabled and sfx_object:
            sfx_object.play()

    def toggle_bgm(self):
        """Toggles background music ON / OFF."""
        self.bgm_enabled = not self.bgm_enabled
        if not self.bgm_enabled:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        else:
            if not self.in_menu and not self.is_paused and not self.is_game_over:
                if self.bgm_loaded and pygame.mixer.get_init():
                    pygame.mixer.music.play(-1)
        self.show_music_menu()

    def toggle_sfx(self):
        """Toggles sound effects ON / OFF."""
        self.sfx_enabled = not self.sfx_enabled
        self.show_music_menu()

    def load_high_scores(self):
        default_scores = {"Easy": 0, "Medium": 0, "Hard": 0}
        if os.path.exists(HIGH_SCORES_FILE):
            try:
                with open(HIGH_SCORES_FILE, "r") as f:
                    data = json.load(f)
                    default_scores.update(data)
                    return default_scores
            except Exception:
                return default_scores
        return default_scores

    def save_high_scores(self):
        try:
            with open(HIGH_SCORES_FILE, "w") as f:
                json.dump(self.high_scores, f)
        except Exception as e:
            print(f"[Error] Failed to save high score: {e}")

    def setup_ui(self):
        t = THEMES[self.current_theme]
        self.root.configure(bg=t["root_bg"])

        # Enable window resizing and maximize by default
        self.root.resizable(True, True)
        try:
            self.root.state("zoomed")  # Launch Maximized
        except Exception:
            self.center_window(DEFAULT_WIDTH, DEFAULT_HEIGHT)

        # Canvas occupying 100% of available screen area with zero margins
        self.canvas = tk.Canvas(
            self.root,
            bg=t["canvas_bg"],
            bd=0,
            highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.root.bind("<Configure>", self.on_window_resize)

    def on_window_resize(self, event):
        """Refreshes layout and background image scaling on window resize or maximize."""
        if event.widget == self.root:
            self._cached_bg_size = None
            if self.in_menu:
                self.show_main_menu()
            else:
                self.draw_background()
                self.update_score_display()

    def get_canvas_size(self):
        """Accurately fetches current canvas dimensions."""
        self.root.update_idletasks()
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w <= 10 or h <= 10:
            w = self.root.winfo_width()
            h = self.root.winfo_height()
        return max(w, DEFAULT_WIDTH), max(h, DEFAULT_HEIGHT)

    def apply_theme(self):
        t = THEMES[self.current_theme]
        self.root.configure(bg=t["root_bg"])
        self.canvas.configure(bg=t["canvas_bg"])
        if self.in_menu:
            self.show_main_menu()
        else:
            self.draw_background()
            self.draw_snake()
            if hasattr(self, "food_coords") and self.food_coords:
                self.draw_rat(self.food_coords[0], self.food_coords[1])
            if hasattr(self, "frog_coords") and self.frog_coords:
                self.draw_frog(self.frog_coords[0], self.frog_coords[1])
            self.update_score_display()

    def center_window(self, width, height):
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = int((screen_w / 2) - (width / 2))
        y = int((screen_h / 2) - (height / 2))
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def setup_menu_bar(self):
        menubar = tk.Menu(self.root)

        game_menu = tk.Menu(menubar, tearoff=0)
        game_menu.add_command(label="Main Menu", command=self.go_to_menu_from_game)
        game_menu.add_command(label="New Game", command=self.start_game, accelerator="Ctrl+N")
        game_menu.add_command(label="Resume / Pause", command=self.toggle_pause, accelerator="Space / P")
        game_menu.add_command(label="Restart", command=self.restart_game, accelerator="R")
        game_menu.add_separator()
        game_menu.add_command(label="High Score", command=self.show_highscore_menu)
        game_menu.add_separator()
        game_menu.add_command(label="Exit", command=self.root.quit, accelerator="Esc")

        theme_menu = tk.Menu(menubar, tearoff=0)
        theme_menu.add_command(label="Light Theme", command=lambda: self.set_theme("Light"))
        theme_menu.add_command(label="Dark Theme", command=lambda: self.set_theme("Dark"))

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Fullscreen", command=self.toggle_fullscreen, accelerator="F11")

        menubar.add_cascade(label="Game Menu", menu=game_menu)
        menubar.add_cascade(label="Theme", menu=theme_menu)
        menubar.add_cascade(label="View", menu=view_menu)

        self.root.config(menu=menubar)

    def set_theme(self, theme_name):
        self.current_theme = theme_name
        self.apply_theme()

    def bind_keys(self):
        self.root.bind("<Left>", lambda e: self.change_direction("left"))
        self.root.bind("<Right>", lambda e: self.change_direction("right"))
        self.root.bind("<Up>", lambda e: self.change_direction("up"))
        self.root.bind("<Down>", lambda e: self.change_direction("down"))

        self.root.bind("<space>", lambda e: self.toggle_pause())
        self.root.bind("<p>", lambda e: self.toggle_pause())
        self.root.bind("<P>", lambda e: self.toggle_pause())
        self.root.bind("<r>", lambda e: self.restart_game())
        self.root.bind("<R>", lambda e: self.restart_game())
        self.root.bind("<Control-n>", lambda e: self.start_game())
        self.root.bind("<F11>", lambda e: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda e: self.handle_escape())

    def toggle_fullscreen(self):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def handle_escape(self):
        if self.is_fullscreen:
            self.toggle_fullscreen()
        elif not self.in_menu:
            self.go_to_menu_from_game()
        else:
            self.root.quit()

    def go_to_menu_from_game(self):
        if not self.is_game_over and not self.in_menu:
            self.is_paused = True
            if pygame.mixer.get_init():
                pygame.mixer.music.pause()
        self.show_main_menu()

    def resume_game(self):
        if self.is_paused and not self.is_game_over:
            self.in_menu = False
            self.is_paused = False
            if self.bgm_enabled and pygame.mixer.get_init():
                pygame.mixer.music.unpause()
            self.canvas.delete(tk.ALL)
            self.draw_background()
            self.draw_snake()
            if hasattr(self, "food_coords") and self.food_coords:
                self.draw_rat(self.food_coords[0], self.food_coords[1])
            if hasattr(self, "frog_coords") and self.frog_coords:
                self.draw_frog(self.frog_coords[0], self.frog_coords[1])
            self.update_score_display()
            self.next_turn()

    def get_resized_bg(self, w, h):
        """Resizes the appropriate background image (menu vs game) to 100% of canvas."""
        raw_target = self.raw_menu_bg if self.in_menu else self.raw_game_bg

        if HAS_PIL and raw_target:
            if self._cached_bg_size == (w, h, self.in_menu):
                return self._cached_menu_bg if self.in_menu else self._cached_game_bg
            try:
                resized = raw_target.resize((w, h), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(resized)
                if self.in_menu:
                    self._cached_menu_bg = photo
                else:
                    self._cached_game_bg = photo
                self._cached_bg_size = (w, h, self.in_menu)
                return photo
            except Exception:
                return None

        # Fallback to static PhotoImage
        return self.menu_bg_image if self.in_menu else self.game_bg_image

    def draw_background(self):
        self.canvas.delete("bg")
        t = THEMES[self.current_theme]
        w, h = self.get_canvas_size()

        bg_img = self.get_resized_bg(w, h)
        bg_drawn = False

        if bg_img:
            try:
                self.canvas.create_image(0, 0, image=bg_img, anchor="nw", tag="bg")
                bg_drawn = True
            except Exception:
                bg_drawn = False

        # Mode 2: Seamless Tiling Fallback
        if not bg_drawn:
            raw_fallback = self.menu_bg_image if self.in_menu else self.game_bg_image
            if raw_fallback:
                try:
                    bg_w = raw_fallback.width()
                    bg_h = raw_fallback.height()
                    if bg_w > 0 and bg_h > 0:
                        for x in range(0, w, bg_w):
                            for y in range(0, h, bg_h):
                                self.canvas.create_image(x, y, image=raw_fallback, anchor="nw", tag="bg")
                        bg_drawn = True
                except Exception:
                    bg_drawn = False

        # Mode 3: Procedural Dot Grid Fallback
        if not bg_drawn:
            dot_color = "#BBF7D0" if self.current_theme == "Light" else "#132B18"
            for x in range(0, w, SPACE_SIZE * 2):
                for y in range(0, h, SPACE_SIZE * 2):
                    self.canvas.create_oval(
                        x + 8, y + 8, x + 12, y + 12, fill=dot_color, outline="", tag="bg"
                    )

        self.canvas.create_rectangle(
            1, 1, w - 1, h - 1, outline=t["border_outer"], width=3, tag="bg"
        )

    # --- Draw Landscape Logo ---
    def draw_logo(self, center_x):
        top_margin = LOGO_TOP_MARGIN
        max_h = LOGO_MAX_HEIGHT

        if HAS_PIL and self.raw_logo_image:
            try:
                orig_w, orig_h = self.raw_logo_image.size
                scale = max_h / float(orig_h)
                new_w = int(orig_w * scale)
                new_h = max_h

                scaled_img = self.raw_logo_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
                self._scaled_logo_image = ImageTk.PhotoImage(scaled_img)

                center_y = top_margin + (new_h / 2)
                self.canvas.create_image(center_x, center_y, image=self._scaled_logo_image, tag="logo")
                return center_y + (new_h / 2)
            except Exception:
                pass

        if self.logo_image:
            logo_h = self.logo_image.height() if hasattr(self.logo_image, "height") else max_h
            center_y = top_margin + (logo_h / 2)
            self.canvas.create_image(center_x, center_y, image=self.logo_image, tag="logo")
            return center_y + (logo_h / 2)

        return top_margin + 100

    # --- Clean Transparent Pill Button ---
    def draw_pill_button(
        self,
        x,
        y,
        width,
        height,
        text,
        command,
        outline=None,
        text_color=None,
    ):
        t = THEMES[self.current_theme]
        if outline is None:
            outline = t["btn_outline"]
        if text_color is None:
            text_color = t["btn_fg"]

        r = height / 2
        x1, y1 = x - width / 2, y - height / 2
        x2, y2 = x + width / 2, y + height / 2

        btn_id = f"pill_{random.randint(10000, 99999)}"

        # Arc & Line Outlines
        self.canvas.create_arc(
            x1, y1, x1 + 2 * r, y2, start=90, extent=180,
            style=tk.ARC, outline=outline, width=2.5, tags=(btn_id, "menu_elem")
        )
        self.canvas.create_arc(
            x2 - 2 * r, y1, x2, y2, start=270, extent=180,
            style=tk.ARC, outline=outline, width=2.5, tags=(btn_id, "menu_elem")
        )
        self.canvas.create_line(
            x1 + r, y1, x2 - r, y1, fill=outline, width=2.5, tags=(btn_id, "menu_elem")
        )
        self.canvas.create_line(
            x1 + r, y2, x2 - r, y2, fill=outline, width=2.5, tags=(btn_id, "menu_elem")
        )

        # Centered Text
        self.canvas.create_text(
            x, y, text=text, font=("consolas", 14, "bold"), fill=text_color, tags=(btn_id, "menu_elem")
        )

        # Invisible Hitbox
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill="", outline="", tags=(btn_id, "menu_elem")
        )

        # Hover Bindings
        self.canvas.tag_bind(btn_id, "<Button-1>", lambda e: command())
        self.canvas.tag_bind(btn_id, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind(btn_id, "<Leave>", lambda e: self.canvas.config(cursor=""))

    def draw_footer(self):
        t = THEMES[self.current_theme]
        w, h = self.get_canvas_size()
        self.canvas.create_text(
            w / 2,
            h - 22,
            font=("consolas", 11, "bold"),
            text="© 2026 RD Developers Pvt Ltd. All Rights Reserved.",
            fill=t["text_main"],
        )

    # --- MAIN MENU SCREEN ---
    def show_main_menu(self):
        self.stop_loops()
        self.in_menu = True
        self.canvas.delete(tk.ALL)
        self.draw_background()

        t = THEMES[self.current_theme]
        w, _ = self.get_canvas_size()

        logo_bottom = self.draw_logo(w / 2)

        # Buttons placed dynamically relative to logo bottom
        curr_y = logo_bottom + BUTTON_GAP_FROM_LOGO
        pill_w = 300
        pill_h = 36

        if self.is_paused and not self.is_game_over:
            self.draw_pill_button(
                w / 2, curr_y, pill_w, pill_h, "Resume", self.resume_game,
                outline="#D97706", text_color="#D97706"
            )
            curr_y += 42

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "Play", self.start_game,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )
        curr_y += 42

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "Difficulty Level", self.show_difficulty_menu,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )
        curr_y += 42

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "Game Theme", self.show_theme_menu,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )
        curr_y += 42

        # 🎵 MUSIC SETTINGS BUTTON
        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "MUSIC", self.show_music_menu,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )
        curr_y += 42

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "High Score", self.show_highscore_menu,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )
        curr_y += 42

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, "Exit Game", self.root.quit,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )

        self.draw_footer()
        self.update_score_display()

    # --- SUBMENU: MUSIC SETTINGS ---
    def show_music_menu(self):
        self.canvas.delete(tk.ALL)
        self.draw_background()

        t = THEMES[self.current_theme]
        w, _ = self.get_canvas_size()

        logo_bottom = self.draw_logo(w / 2)

        self.canvas.create_text(
            w / 2, logo_bottom + 20, font=("consolas", 18, "bold"), text="MUSIC SETTINGS", fill=t["header_fg"]
        )

        curr_y = logo_bottom + 70
        pill_w = 320
        pill_h = 38

        # Option 1: Background Music Toggle
        bgm_status = "ON" if self.bgm_enabled else "OFF"
        bgm_label = f"Background Music: {bgm_status}"
        bgm_border = t["border_inner"] if self.bgm_enabled else t["btn_outline"]
        bgm_color = t["header_fg"] if self.bgm_enabled else "#DC2626"

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, bgm_label, self.toggle_bgm,
            outline=bgm_border, text_color=bgm_color
        )
        curr_y += 52

        # Option 2: Sound Effect Toggle
        sfx_status = "ON" if self.sfx_enabled else "OFF"
        sfx_label = f"Sound Effect: {sfx_status}"
        sfx_border = t["border_inner"] if self.sfx_enabled else t["btn_outline"]
        sfx_color = t["header_fg"] if self.sfx_enabled else "#DC2626"

        self.draw_pill_button(
            w / 2, curr_y, pill_w, pill_h, sfx_label, self.toggle_sfx,
            outline=sfx_border, text_color=sfx_color
        )
        curr_y += 55

        # Back Button
        self.draw_pill_button(
            w / 2, curr_y + 10, 180, 36, "← Back", self.show_main_menu,
            outline="#DC2626", text_color="#DC2626"
        )
        self.draw_footer()

    # --- SUBMENU 1: DIFFICULTY LEVEL ---
    def show_difficulty_menu(self):
        self.canvas.delete(tk.ALL)
        self.draw_background()

        t = THEMES[self.current_theme]
        w, _ = self.get_canvas_size()

        logo_bottom = self.draw_logo(w / 2)

        self.canvas.create_text(
            w / 2, logo_bottom + 20, font=("consolas", 18, "bold"), text="SELECT DIFFICULTY", fill=t["header_fg"]
        )

        curr_y = logo_bottom + 65
        pill_w = 280
        pill_h = 38

        for level in ["Easy", "Medium", "Hard"]:
            is_selected = self.difficulty == level
            label_text = f"● {level}" if is_selected else level
            border_col = t["border_inner"] if is_selected else t["btn_outline"]
            txt_color = t["header_fg"] if is_selected else t["btn_fg"]

            def set_diff(lvl=level):
                self.difficulty = lvl
                self.show_difficulty_menu()

            self.draw_pill_button(
                w / 2, curr_y, pill_w, pill_h, label_text, set_diff,
                outline=border_col, text_color=txt_color
            )
            curr_y += 48

        self.draw_pill_button(
            w / 2, curr_y + 15, 180, 36, "← Back", self.show_main_menu,
            outline="#DC2626", text_color="#DC2626"
        )
        self.draw_footer()

    # --- SUBMENU 2: GAME THEME ---
    def show_theme_menu(self):
        self.canvas.delete(tk.ALL)
        self.draw_background()

        t = THEMES[self.current_theme]
        w, _ = self.get_canvas_size()

        logo_bottom = self.draw_logo(w / 2)

        self.canvas.create_text(
            w / 2, logo_bottom + 20, font=("consolas", 18, "bold"), text="SELECT THEME", fill=t["header_fg"]
        )

        curr_y = logo_bottom + 70
        pill_w = 280
        pill_h = 38

        for theme_name in ["Light", "Dark"]:
            is_selected = self.current_theme == theme_name
            label_text = f"● {theme_name} Theme" if is_selected else f"{theme_name} Theme"
            border_col = t["border_inner"] if is_selected else t["btn_outline"]
            txt_color = t["header_fg"] if is_selected else t["btn_fg"]

            def switch_theme(tn=theme_name):
                self.current_theme = tn
                self.apply_theme()
                self.show_theme_menu()

            self.draw_pill_button(
                w / 2, curr_y, pill_w, pill_h, label_text, switch_theme,
                outline=border_col, text_color=txt_color
            )
            curr_y += 55

        self.draw_pill_button(
            w / 2, curr_y + 15, 180, 36, "← Back", self.show_main_menu,
            outline="#DC2626", text_color="#DC2626"
        )
        self.draw_footer()

    # --- SUBMENU 3: HIGH SCORE ---
    def show_highscore_menu(self):
        self.canvas.delete(tk.ALL)
        self.draw_background()

        t = THEMES[self.current_theme]
        w, _ = self.get_canvas_size()

        logo_bottom = self.draw_logo(w / 2)

        self.canvas.create_text(
            w / 2, logo_bottom + 20, font=("consolas", 18, "bold"), text="HIGH SCORES", fill=t["header_fg"]
        )

        curr_x = w / 2 - 120
        for lvl in ["Easy", "Medium", "Hard"]:
            is_selected = (self.difficulty == lvl)
            b_col = t["border_inner"] if is_selected else t["btn_outline"]
            t_col = t["header_fg"] if is_selected else t["btn_fg"]

            def change_hs_diff(l=lvl):
                self.difficulty = l
                self.show_highscore_menu()

            self.draw_pill_button(
                curr_x, logo_bottom + 65, 100, 32, lvl, change_hs_diff,
                outline=b_col, text_color=t_col
            )
            curr_x += 120

        score_val = self.high_scores.get(self.difficulty, 0)
        self.canvas.create_text(
            w / 2, logo_bottom + 120, font=("consolas", 30, "bold"), text=f"{score_val} Pts", fill=t["header_fg"]
        )

        self.draw_pill_button(
            w / 2, logo_bottom + 175, 180, 36, "← Back", self.show_main_menu,
            outline="#DC2626", text_color="#DC2626"
        )
        self.draw_footer()

    # --- GAMEPLAY FUNCTIONS ---
    def start_game(self):
        self.stop_loops()
        self.in_menu = False
        self.score = 0
        self.direction = "right"
        self.is_paused = False
        self.is_game_over = False
        self.phase = 0.0
        self.frog_coords = None

        if self.bgm_enabled and self.bgm_loaded and pygame.mixer.get_init():
            try:
                pygame.mixer.music.play(-1)
            except Exception as e:
                print(f"[Audio Error] Failed to play BGM: {e}")

        self.canvas.delete(tk.ALL)
        self.draw_background()
        self.update_score_display()

        w, h = self.get_canvas_size()
        start_x = (int(w / 2) // SPACE_SIZE) * SPACE_SIZE
        start_y = (int(h / 2) // SPACE_SIZE) * SPACE_SIZE
        self.snake_coords = [
            [start_x - (i * SPACE_SIZE), start_y] for i in range(BODY_PARTS)
        ]

        self.spawn_food()
        self.draw_snake()
        self.next_turn()

    def restart_game(self):
        self.start_game()

    def stop_loops(self):
        if self.game_loop_id:
            self.root.after_cancel(self.game_loop_id)
            self.game_loop_id = None
        if self.frog_timer_id:
            self.root.after_cancel(self.frog_timer_id)
            self.frog_timer_id = None

    def get_current_speed(self):
        preset = DIFFICULTIES[self.difficulty]
        speed = preset["base_speed"] - (self.score * preset["decay"])
        return int(max(preset["min_speed"], speed))

    def spawn_food(self):
        w, h = self.get_canvas_size()
        max_x = (int(w) // SPACE_SIZE) - 2
        max_y = (int(h) // SPACE_SIZE) - 2

        while True:
            x = random.randint(1, max_x) * SPACE_SIZE
            y = random.randint(1, max_y) * SPACE_SIZE
            if [x, y] not in self.snake_coords and [x, y] != self.frog_coords:
                break

        self.food_coords = [x, y]
        self.draw_rat(x, y)

        if self.score > 0 and self.score % 5 == 0 and self.frog_coords is None:
            self.spawn_frog()

    def spawn_frog(self):
        w, h = self.get_canvas_size()
        max_x = (int(w) // SPACE_SIZE) - 2
        max_y = (int(h) // SPACE_SIZE) - 2

        while True:
            x = random.randint(1, max_x) * SPACE_SIZE
            y = random.randint(1, max_y) * SPACE_SIZE
            if [x, y] not in self.snake_coords and [x, y] != self.food_coords:
                break

        self.frog_coords = [x, y]
        self.frog_time_left = 75
        self.draw_frog(x, y)

    def draw_rat(self, x, y):
        self.canvas.delete("food")

        if self.rat_image:
            self.canvas.create_image(
                x + (SPACE_SIZE / 2),
                y + (SPACE_SIZE / 2),
                image=self.rat_image,
                tag="food",
            )
        else:
            self.canvas.create_line(
                x + 3, y + 16, x - 5, y + 20, fill="#F472B6", width=2, capstyle=tk.ROUND, tag="food"
            )
            self.canvas.create_oval(
                x + 3, y + 5, x + 19, y + 18, fill="#64748B", outline="#475569", tag="food"
            )
            self.canvas.create_oval(
                x + 5, y + 1, x + 10, y + 7, fill="#F472B6", outline="#E11D48", tag="food"
            )
            self.canvas.create_oval(
                x + 11, y + 1, x + 16, y + 7, fill="#F472B6", outline="#E11D48", tag="food"
            )
            self.canvas.create_oval(
                x + 15, y + 8, x + 17, y + 10, fill="black", tag="food"
            )
            self.canvas.create_oval(
                x + 18, y + 10, x + 21, y + 13, fill="#F472B6", tag="food"
            )

    def draw_frog(self, x, y):
        self.canvas.delete("frog")

        if self.frog_image:
            self.canvas.create_image(
                x + (SPACE_SIZE / 2),
                y + (SPACE_SIZE / 2),
                image=self.frog_image,
                tag="frog",
            )
        else:
            self.canvas.create_oval(
                x + 1, y + 12, x + 7, y + 20, fill="#15803D", tag="frog"
            )
            self.canvas.create_oval(
                x + 15, y + 12, x + 21, y + 20, fill="#15803D", tag="frog"
            )
            self.canvas.create_oval(
                x + 4, y + 6, x + 18, y + 19, fill="#22C55E", outline="#16A34A", width=1, tag="frog"
            )
            self.canvas.create_oval(
                x + 4, y + 2, x + 9, y + 8, fill="#A3E635", tag="frog"
            )
            self.canvas.create_oval(
                x + 13, y + 2, x + 18, y + 8, fill="#A3E635", tag="frog"
            )
            self.canvas.create_oval(
                x + 6, y + 4, x + 8, y + 6, fill="black", tag="frog"
            )
            self.canvas.create_oval(
                x + 14, y + 4, x + 16, y + 6, fill="black", tag="frog"
            )
            self.canvas.create_text(
                x + 11, y - 6, text="+5", font=("consolas", 9, "bold"), fill="#FACC15", tag="frog"
            )

    def get_slither_offset(self, index):
        amplitude = 4.0
        wave = math.sin(self.phase - (index * math.pi)) * amplitude
        if self.direction in ["left", "right"]:
            return 0, wave
        else:
            return wave, 0

    def draw_snake(self):
        self.canvas.delete("snake")

        points = []
        for i, (x, y) in enumerate(self.snake_coords):
            ox, oy = self.get_slither_offset(i)
            px = x + (SPACE_SIZE / 2) + ox
            py = y + (SPACE_SIZE / 2) + oy
            points.append((px, py))

        sub_ribbons = []
        current_ribbon = [points[0]]

        for i in range(1, len(points)):
            prev = points[i - 1]
            curr = points[i]
            if math.hypot(curr[0] - prev[0], curr[1] - prev[1]) > SPACE_SIZE * 2:
                sub_ribbons.append(current_ribbon)
                current_ribbon = [curr]
            else:
                current_ribbon.append(curr)
        sub_ribbons.append(current_ribbon)

        for ribbon in sub_ribbons:
            flat_pts = [coord for pt in ribbon for coord in pt]
            if len(flat_pts) >= 4:
                self.canvas.create_line(
                    flat_pts,
                    smooth=True,
                    splinesteps=12,
                    width=18,
                    fill="#065F46",
                    capstyle=tk.ROUND,
                    joinstyle=tk.ROUND,
                    tag="snake",
                )
                self.canvas.create_line(
                    flat_pts,
                    smooth=True,
                    splinesteps=12,
                    width=14,
                    fill="#10B981",
                    capstyle=tk.ROUND,
                    joinstyle=tk.ROUND,
                    tag="snake",
                )
                self.canvas.create_line(
                    flat_pts,
                    smooth=True,
                    splinesteps=12,
                    width=4,
                    fill="#A3E635",
                    capstyle=tk.ROUND,
                    joinstyle=tk.ROUND,
                    tag="snake",
                )

        hx, hy = points[0]

        if self.head_image:
            self.canvas.create_image(hx, hy, image=self.head_image, tag="snake")
        else:
            self.canvas.create_oval(
                hx - 10, hx - 10, hx + 10, hy + 10, fill="#059669", outline="#047857", width=2, tag="snake"
            )

            if self.direction == "right":
                e1, e2 = (hx + 5, hy - 5), (hx + 5, hy + 5)
                tongue = [(hx + 12, hy), (hx + 17, hy - 3), (hx + 17, hy + 3)]
            elif self.direction == "left":
                e1, e2 = (hx - 5, hy - 5), (hx - 5, hy + 5)
                tongue = [(hx - 12, hy), (hx - 17, hy - 3), (hx - 17, hy + 3)]
            elif self.direction == "up":
                e1, e2 = (hx - 5, hy - 5), (hx + 5, hy - 5)
                tongue = [(hx, hy - 12), (hx - 3, hy - 17), (hx + 3, hy - 17)]
            else:
                e1, e2 = (hx - 5, hy + 5), (hx + 5, hy + 5)
                tongue = [(hx, hy + 12), (hx - 3, hy + 17), (hx + 3, hy + 17)]

            self.canvas.create_line(
                tongue[0][0], tongue[0][1], tongue[1][0], tongue[1][1], fill="#EF4444", width=2, tag="snake"
            )
            self.canvas.create_line(
                tongue[0][0], tongue[0][1], tongue[2][0], tongue[2][1], fill="#EF4444", width=2, tag="snake"
            )

            for ex, ey in [e1, e2]:
                self.canvas.create_oval(
                    ex - 3, ey - 3, ex + 3, ey + 3, fill="white", outline="black", tag="snake"
                )
                self.canvas.create_oval(
                    ex - 1, ey - 1, ex + 1, ey + 1, fill="black", tag="snake"
                )

    def toggle_pause(self):
        if self.is_game_over or self.in_menu:
            return

        self.is_paused = not self.is_paused
        w, h = self.get_canvas_size()
        if self.is_paused:
            if pygame.mixer.get_init():
                pygame.mixer.music.pause()
            if self.game_loop_id:
                self.root.after_cancel(self.game_loop_id)
                self.game_loop_id = None
            self.canvas.create_text(
                w / 2, h / 2, font=("consolas", 36, "bold"), text="PAUSED", fill="#FBBF24", tag="pause_text"
            )
        else:
            if self.bgm_enabled and pygame.mixer.get_init():
                pygame.mixer.music.unpause()
            self.canvas.delete("pause_text")
            self.next_turn()

    def change_direction(self, new_dir):
        if self.is_paused or self.is_game_over or self.in_menu:
            return

        if new_dir == "left" and self.direction != "right":
            self.direction = new_dir
        elif new_dir == "right" and self.direction != "left":
            self.direction = new_dir
        elif new_dir == "up" and self.direction != "down":
            self.direction = new_dir
        elif new_dir == "down" and self.direction != "up":
            self.direction = new_dir

    def next_turn(self):
        if self.is_paused or self.is_game_over or self.in_menu:
            return

        self.phase += 0.40
        x, y = self.snake_coords[0]

        if self.direction == "up":
            y -= SPACE_SIZE
        elif self.direction == "down":
            y += SPACE_SIZE
        elif self.direction == "left":
            x -= SPACE_SIZE
        elif self.direction == "right":
            x += SPACE_SIZE

        w, h = self.get_canvas_size()
        # Screen Wrap
        x = x % w
        y = y % h

        if self.frog_coords:
            self.frog_time_left -= 1
            if self.frog_time_left <= 0:
                self.frog_coords = None
                self.canvas.delete("frog")

        # Check eating Rat Bait (+1)
        if (
            abs(x - self.food_coords[0]) < SPACE_SIZE
            and abs(y - self.food_coords[1]) < SPACE_SIZE
        ):
            self.play_sfx(self.eat_sfx)
            self.score += 1
            if self.score > self.high_scores.get(self.difficulty, 0):
                self.high_scores[self.difficulty] = self.score
                self.save_high_scores()
            self.update_score_display()
            self.spawn_food()

        # Check eating Frog Bonus (+5)
        elif (
            self.frog_coords
            and abs(x - self.frog_coords[0]) < SPACE_SIZE
            and abs(y - self.frog_coords[1]) < SPACE_SIZE
        ):
            self.play_sfx(self.bonus_sfx)
            self.score += 5
            if self.score > self.high_scores.get(self.difficulty, 0):
                self.high_scores[self.difficulty] = self.score
                self.save_high_scores()
            self.frog_coords = None
            self.canvas.delete("frog")
            self.update_score_display()
        else:
            del self.snake_coords[-1]

        # Self-Collision Check
        for bx, by in self.snake_coords:
            if abs(x - bx) < (SPACE_SIZE / 2) and abs(y - by) < (SPACE_SIZE / 2):
                self.game_over()
                return

        self.snake_coords.insert(0, [x, y])
        self.draw_snake()

        current_speed = self.get_current_speed()
        self.game_loop_id = self.root.after(current_speed, self.next_turn)

    # --- Live Score Overlay on Top-Right Corner ---
    def update_score_display(self):
        self.canvas.delete("score_overlay")
        if not self.in_menu:
            t = THEMES[self.current_theme]
            w, _ = self.get_canvas_size()
            self.canvas.create_text(
                w - 30,
                30,
                text=f"Score: {self.score}",
                font=("consolas", 20, "bold"),
                fill=t["header_fg"],
                anchor="ne",
                tag="score_overlay",
            )

    def game_over(self):
        self.is_game_over = True

        if pygame.mixer.get_init():
            pygame.mixer.music.stop()

        self.play_sfx(self.gameover_sfx)

        self.canvas.delete("snake")
        self.canvas.delete("food")
        self.canvas.delete("frog")
        self.canvas.delete("score_overlay")

        t = THEMES[self.current_theme]
        w, h = self.get_canvas_size()

        # Logo on Game Over Screen
        logo_bottom = self.draw_logo(w / 2)

        self.canvas.create_text(
            w / 2, logo_bottom + 35, font=("consolas", 36, "bold"), text="GAME OVER", fill="#EF4444"
        )
        self.canvas.create_text(
            w / 2, logo_bottom + 85, font=("consolas", 16),
            text=f"Final Score: {self.score}\nHigh Score ({self.difficulty}): {self.high_scores.get(self.difficulty, 0)}",
            fill=t["text_main"], justify="center"
        )

        self.draw_pill_button(
            w / 2 - 90, logo_bottom + 155, 150, 38, "RESTART", self.start_game,
            outline=t["btn_outline"], text_color=t["btn_fg"]
        )

        self.draw_pill_button(
            w / 2 + 90, logo_bottom + 155, 150, 38, "MAIN MENU", self.show_main_menu,
            outline="#DC2626", text_color="#DC2626"
        )
        self.draw_footer()


if __name__ == "__main__":
    root = tk.Tk()
    game = SnakeGame(root)
    root.mainloop()