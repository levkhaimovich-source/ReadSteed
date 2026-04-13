import customtkinter as ctk
import tkinter as tk
from rsvp_engine import tokenize_text, process_word_for_display, get_delay_multiplier
from database import init_db, current_user, logout, save_progress, load_progress
from auth_screen import AuthScreen
from ad_screen import AdScreen
from payment_screen import PaymentScreen
from promo_screen import PromoScreen

class MainAppFrame(ctk.CTkFrame):
    def __init__(self, master, on_upgrade, on_logout):
        super().__init__(master, fg_color="transparent")
        self.master_app = master
        self.on_upgrade = on_upgrade
        self.on_logout = on_logout
        
        # State variables
        self.words = []
        self.current_idx = 0
        self.is_playing = False
        self.wpm = 300
        self._scheduled_task = None
        self.text_color = "white"
        
        self.setup_ui()
        
    def setup_ui(self):
        self.grid_rowconfigure(0, weight=0) # Top bar
        self.grid_rowconfigure(1, weight=1) # Input area
        self.grid_rowconfigure(2, weight=0) # Control bar
        self.grid_rowconfigure(3, weight=1) # RSVP display area
        self.grid_columnconfigure(0, weight=1)
        
        # 0. Top Bar
        self.top_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, padx=20, pady=(10, 0), sticky="ew")
        self.top_bar.grid_columnconfigure(1, weight=1)
        
        user_info = current_user["username"]
        if current_user["is_premium"]:
            user_info += " (Premium)"
            
        self.user_label = ctk.CTkLabel(self.top_bar, text=f"User: {user_info}", font=ctk.CTkFont(weight="bold"))
        self.user_label.grid(row=0, column=0, sticky="w", padx=(0, 20))
        
        self.appearance_mode_menu = ctk.CTkOptionMenu(self.top_bar, values=["Dark", "Light"], command=self.change_appearance_mode)
        self.appearance_mode_menu.grid(row=0, column=1, sticky="w")
        self.appearance_mode_menu.set("Dark")
        
        # Upgrade / Logout buttons
        top_btn_frame = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        top_btn_frame.grid(row=0, column=2, sticky="e")
        
        if not current_user["is_guest"]:
            self.save_btn = ctk.CTkButton(top_btn_frame, text="Save Progress", command=self.handle_save, width=100)
            self.save_btn.pack(side="left", padx=5)
            self.load_btn = ctk.CTkButton(top_btn_frame, text="Load Progress", command=self.handle_load, width=100)
            self.load_btn.pack(side="left", padx=5)
        
        if not current_user["is_premium"] and not current_user["is_guest"]:
            self.upgrade_btn = ctk.CTkButton(top_btn_frame, text="Upgrade to Premium", command=self.on_upgrade, fg_color="#f39c12", hover_color="#e67e22")
            self.upgrade_btn.pack(side="left", padx=5)
            
        self.logout_btn = ctk.CTkButton(top_btn_frame, text="Logout", command=self.on_logout, width=80)
        self.logout_btn.pack(side="left", padx=5)
        
        self.toggle_input_btn = ctk.CTkButton(top_btn_frame, text="Focus Mode", command=self.toggle_focus_mode, width=100)
        self.toggle_input_btn.pack(side="left", padx=5)
        
        # 1. Input Area
        self.input_text = ctk.CTkTextbox(self, font=ctk.CTkFont(size=14))
        self.input_text.grid(row=1, column=0, padx=20, pady=(10, 10), sticky="nsew")
        
        default_text = (
            "Paste your text here to begin reading. "
            "Rapid Serial Visual Presentation allows you to read faster by eliminating "
            "the need to move your eyes across the page. This application centers the "
            "Optimal Recognition Point (ORP) so your eyes can stay perfectly still!"
        )
        self.input_text.insert("0.0", default_text)
        
        # 2. Control Panels
        control_frame = ctk.CTkFrame(self)
        control_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        control_frame.grid_columnconfigure(0, weight=1)
        control_frame.grid_columnconfigure(1, weight=1)
        control_frame.grid_columnconfigure(2, weight=1)
        
        # Buttons
        buttons_frame = ctk.CTkFrame(control_frame, fg_color="transparent")
        buttons_frame.grid(row=0, column=0, pady=10, padx=10, sticky="w")
        
        self.play_btn = ctk.CTkButton(buttons_frame, text="Play", command=self.master_app.handle_play_request, width=80)
        self.play_btn.pack(side="left", padx=5)
        
        self.reset_btn = ctk.CTkButton(buttons_frame, text="Reset", command=self.reset_reader, width=80, fg_color="gray30", hover_color="gray20")
        self.reset_btn.pack(side="left", padx=5)
        
        # WPM Slider
        wpm_frame = ctk.CTkFrame(control_frame, fg_color="transparent")
        wpm_frame.grid(row=0, column=1, pady=10, padx=10)
        
        self.wpm_label = ctk.CTkLabel(wpm_frame, text=f"Speed: {self.wpm} WPM")
        self.wpm_label.pack(side="top")
        
        self.wpm_slider = ctk.CTkSlider(wpm_frame, from_=100, to=1000, number_of_steps=180, command=self.update_wpm)
        self.wpm_slider.set(self.wpm)
        self.wpm_slider.pack(side="bottom", fill="x")
        
        # Progress Label
        self.progress_label = ctk.CTkLabel(control_frame, text="0 / 0")
        self.progress_label.grid(row=0, column=2, pady=10, padx=20, sticky="e")
        
        # 3. RSVP Display Area
        self.display_frame = ctk.CTkFrame(self, fg_color="#242424", corner_radius=10)
        self.display_frame.grid(row=3, column=0, padx=20, pady=(10, 20), sticky="nsew")
        self.display_frame.pack_propagate(False) # Keep canvas size standard
        
        # Tkinter canvas works best for precise multi-part text drawing
        self.canvas = tk.Canvas(self.display_frame, bg="#242424", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=20, pady=20)
        
        self.canvas.bind("<Configure>", lambda e: self.draw_placeholder())
        
    def change_appearance_mode(self, new_mode: str):
        ctk.set_appearance_mode(new_mode)
        if new_mode == "Dark":
            self.display_frame.configure(fg_color="#242424")
            self.canvas.configure(bg="#242424")
            self.text_color = "white"
        else:
            self.display_frame.configure(fg_color="#EBEBEB")
            self.canvas.configure(bg="#EBEBEB")
            self.text_color = "black"
            
        self._redraw_current_canvas()
        
    def _redraw_current_canvas(self):
        if not self.words:
            self.draw_placeholder()
            return
            
        if self.current_idx == 0:
            self.draw_placeholder()
        elif self.current_idx >= len(self.words):
            self.draw_finished()
        else:
            word_idx_to_draw = self.current_idx - 1 if self.current_idx > 0 else 0
            self.draw_word(self.words[word_idx_to_draw])

    def toggle_focus_mode(self):
        if self.input_text.winfo_viewable():
            self.input_text.grid_remove()
            self.toggle_input_btn.configure(text="Exit Focus Mode")
            self.grid_rowconfigure(3, weight=3)
        else:
            self.input_text.grid()
            self.toggle_input_btn.configure(text="Focus Mode")
            self.grid_rowconfigure(3, weight=1)

    def handle_save(self):
        text = self.input_text.get("0.0", "end")
        save_progress(text, self.current_idx)
        print("Progress saved!")

    def handle_load(self):
        text, idx = load_progress()
        if text:
            self.input_text.delete("0.0", "end")
            self.input_text.insert("0.0", text)
            self.load_text()
            self.current_idx = min(idx, len(self.words)-1) if self.words else 0
            self.update_progress()
            self.draw_placeholder()
            print("Progress loaded!")

    def update_wpm(self, value):
        self.wpm = int(value)
        self.wpm_label.configure(text=f"Speed: {self.wpm} WPM")
        
    def load_text(self):
        text = self.input_text.get("0.0", "end")
        self.words = tokenize_text(text)
        if self.current_idx >= len(self.words):
            self.current_idx = 0
            
    def actually_start_reader(self):
        if not self.words or self.current_idx == 0:
            self.load_text()
            
        if not self.words:
            return
            
        self.is_playing = True
        self.play_btn.configure(text="Pause")
        self.read_next_word()
        
    def pause_reader(self):
        self.is_playing = False
        self.play_btn.configure(text="Play")
        if self._scheduled_task:
            self.after_cancel(self._scheduled_task)
            self._scheduled_task = None
            
    def reset_reader(self):
        self.pause_reader()
        self.current_idx = 0
        self.load_text()
        self.update_progress()
        self.draw_placeholder()
        
    def read_next_word(self):
        if not self.is_playing:
            return
            
        if self.current_idx >= len(self.words):
            self.pause_reader()
            self.draw_finished()
            return
            
        word = self.words[self.current_idx]
        self.draw_word(word)
        
        self.current_idx += 1
        self.update_progress()
        
        base_delay_ms = (60.0 / self.wpm) * 1000
        multiplier = get_delay_multiplier(word)
        delay = int(base_delay_ms * multiplier)
        
        self._scheduled_task = self.after(delay, self.read_next_word)
        
    def update_progress(self):
        self.progress_label.configure(text=f"{self.current_idx} / {len(self.words)}")
        
    def draw_placeholder(self):
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1: 
            return 
        
        self._draw_center_lines(width, height)
        self.canvas.create_text(width//2, height//2, text="Ready", font=("Consolas", 32, "bold"), fill="gray50")
        
    def draw_finished(self):
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        self._draw_center_lines(width, height)
        self.canvas.create_text(width//2, height//2, text="Finished", font=("Consolas", 32, "bold"), fill="gray50")
        
        self.master_app.check_for_promo()

    def _draw_center_lines(self, width, height):
        center_x = width // 2
        center_y = height // 2
        self.canvas.create_line(center_x, center_y - 40, center_x, center_y - 25, fill="gray40", width=2)
        self.canvas.create_line(center_x, center_y + 40, center_x, center_y + 25, fill="gray40", width=2)
        
    def draw_word(self, word):
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        
        if width <= 1: return
        
        self._draw_center_lines(width, height)
        
        prefix, focus, suffix = process_word_for_display(word)
        
        font = ("Consolas", 40, "bold")
        center_x = width // 2
        center_y = height // 2
        
        focus_id = self.canvas.create_text(center_x, center_y, text=focus, font=font, fill="#e74c3c")
        
        bbox = self.canvas.bbox(focus_id)
        if bbox:
            f_left, f_top, f_right, f_bottom = bbox
            if prefix:
                self.canvas.create_text(f_left, center_y, text=prefix, font=font, fill=self.text_color, anchor="e")
            if suffix:
                self.canvas.create_text(f_right, center_y, text=suffix, font=font, fill=self.text_color, anchor="w")


class RSVPApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        init_db()

        self.title("RSVP Reader")
        self.geometry("800x600")
        self.minsize(600, 500)
        
        self.is_fullscreen = False
        self.bind("<F11>", self.toggle_fullscreen)
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.current_frame = None
        
        self.show_auth_screen()
        
    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.attributes("-fullscreen", self.is_fullscreen)
        
    def switch_frame(self, frame_class, **kwargs):
        if self.current_frame is not None:
            self.current_frame.destroy()
            
        self.current_frame = frame_class(self, **kwargs)
        self.current_frame.grid(row=0, column=0, sticky="nsew")
        
    def show_auth_screen(self):
        self.switch_frame(AuthScreen, on_success_callback=self.show_main_app)
        
    def show_main_app(self):
        self.switch_frame(MainAppFrame, on_upgrade=self.show_payment_screen, on_logout=self.handle_logout)
        self.main_app_frame = self.current_frame # Store for later ad recovery
        
    def show_payment_screen(self):
        self.switch_frame(PaymentScreen, on_success_callback=self.show_main_app, on_cancel_callback=self.show_main_app)
        
    def show_ad_screen(self, on_complete):
        # We don't want to destroy the main app frame, just overlay or switch temporarily
        # Better yet, since we use `switch_frame` which deletes the frame, we might lose 
        # reading progress if we destroy MainAppFrame.
        # Let's grid_remove main app frame, and grid a new ad frame.
        self.current_frame.grid_remove()
        
        self.ad_frame = AdScreen(self, on_complete_callback=lambda: self.end_ad(on_complete))
        self.ad_frame.grid(row=0, column=0, sticky="nsew")
        self.ad_frame.start_ad()
        
    def end_ad(self, on_complete):
        self.ad_frame.destroy()
        self.current_frame.grid()
        on_complete()

    def handle_play_request(self):
        # MainAppFrame tells App that Play was pressed.
        # Check if premium OR if it's already playing (pause button was pressed)
        if self.current_frame.is_playing:
            # It's currently playing, let them pause without an ad
            self.current_frame.pause_reader()
            return

        if current_user["is_premium"]:
            self.current_frame.actually_start_reader()
        else:
            # Show Ad first
            self.show_ad_screen(on_complete=self.current_frame.actually_start_reader)

    def check_for_promo(self):
        if current_user["is_guest"]:
            self.show_promo_screen("Create an Account", "Track your reading progress across sessions.", "Sign Up", self.handle_logout)
        elif not current_user["is_premium"]:
            self.show_promo_screen("Go Premium", "Support the developer and remove all ads.", "Upgrade", self.show_payment_screen)
            
    def show_promo_screen(self, title, desc, btn_text, action_cmd):
        self.current_frame.grid_remove()
        
        def on_dismiss():
            self.promo_frame.destroy()
            self.current_frame.grid()
            
        def on_act():
            self.promo_frame.destroy()
            action_cmd()
            
        self.promo_frame = PromoScreen(self, title, desc, btn_text, on_act, on_dismiss)
        self.promo_frame.grid(row=0, column=0, sticky="nsew")

    def handle_logout(self):
        logout()
        self.show_auth_screen()


if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    
    app = RSVPApp()
    app.mainloop()
