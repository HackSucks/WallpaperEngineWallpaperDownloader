import customtkinter as ctk
import threading
import base64
import re
import os
import sys
import io
import subprocess
from datetime import datetime
from tkinter import filedialog, messagebox
from PIL import Image

# --- Dependencies Check ---
try:
    import requests
    from bs4 import BeautifulSoup
    DEPENDENCIES_OK = True
except ImportError:
    DEPENDENCIES_OK = False

try:
    import pygame
    # Pre-init to fix stuttering: 44.1kHz, 16-bit, stereo, 4096 buffer
    pygame.mixer.pre_init(44100, -16, 2, 4096)
    pygame.mixer.init()
    pygame.mixer.music.set_volume(0.3) # Default to 30% volume
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False

# --- Configuration ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

ACCOUNTS = {
    'ruiiixx': 'UzY3R0JUQjgzRDNZ', 'premexilmenledgconis': 'M3BYYkhaSmxEYg==',
    'vAbuDy': 'Qm9vbHE4dmlw', 'adgjl1182': 'UUVUVU85OTk5OQ==',
    'gobjj16182': 'enVvYmlhbzgyMjI=', '787109690': 'SHVjVXhZTVFpZzE1'
}

EASTER_EGG_URL = "https://ih1.redbubble.net/image.5587214149.8176/bg,f8f8f8-flat,750x,075,f-pad,750x1000,f8f8f8.jpg"

class WorkshopCard(ctk.CTkFrame):
    def __init__(self, master, item_data, toggle_callback):
        super().__init__(master, fg_color="#1e1e2f", corner_radius=12, border_width=1, border_color="#333333")
        self.data = item_data
        self.toggle_callback = toggle_callback
        self.grid_columnconfigure(1, weight=1)

        self.chk = ctk.CTkCheckBox(self, text="", width=24, command=self._on_toggle, corner_radius=6,
                                   fg_color="#7c3aed", hover_color="#5b21b6")
        self.chk.grid(row=0, column=0, rowspan=2, padx=12, pady=10)

        title_text = (item_data['title'][:40] + '..') if len(item_data['title']) > 40 else item_data['title']
        self.lbl_title = ctk.CTkLabel(self, text=title_text, font=("Roboto Medium", 13), anchor="w")
        self.lbl_title.grid(row=0, column=1, sticky="sw", padx=(0, 10), pady=(8, 0))

        self.lbl_meta = ctk.CTkLabel(self, text=f"ID: {item_data['id']} • {item_data['author']}", 
                                     font=("Roboto", 10), text_color="#a1a1aa", anchor="w")
        self.lbl_meta.grid(row=1, column=1, sticky="nw", padx=(0, 10), pady=(0, 8))

        self.img_label = ctk.CTkLabel(self, text="", width=50, height=50, fg_color="#0f0f12", corner_radius=8)
        self.img_label.grid(row=0, column=2, rowspan=2, padx=12, pady=5)
        
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        
        if item_data['preview']:
            threading.Thread(target=self._load_image, daemon=True).start()

    def _on_enter(self, e):
        self.configure(border_color="#7c3aed", fg_color="#262638")

    def _on_leave(self, e):
        self.configure(border_color="#333333", fg_color="#1e1e2f")

    def _on_toggle(self):
        self.data['selected'] = self.chk.get()
        self.toggle_callback()

    def _load_image(self):
        try:
            res = requests.get(self.data['preview'], timeout=5)
            if res.status_code == 200:
                pil_img = Image.open(io.BytesIO(res.content))
                ctk_img = ctk.CTkImage(pil_img, size=(50, 50))
                self.img_label.configure(image=ctk_img)
        except: pass

class UltimateDownloader(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Wallpaper Engine Workshop v1.1")
        self.geometry("1000x700")
        self.minsize(900, 600)
        
        self.save_path = self._load_state('path.cfg')
        self.items = []
        self.page = 1
        self.music_playing = False
        self.raw_bg_image = None # Keep original PIL image for resizing

        self._setup_layout()
        
        # Bind resize event to handle background
        self.bind("<Configure>", self._on_resize)
        
        if not DEPENDENCIES_OK:
            messagebox.showwarning("Missing Libs", "Please install requests, bs4, and pillow.")

    def _setup_layout(self):
        # 1. Background Layer
        self.bg_frame = ctk.CTkLabel(self, text="")
        self.bg_frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.bg_frame.lower()

        # 2. Main Grid
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # --- Top Bar ---
        self.top_bar = ctk.CTkFrame(self, height=40, fg_color="#111116", corner_radius=0)
        self.top_bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        
        ctk.CTkLabel(self.top_bar, text=" ✨ WE Downloader", font=("Roboto", 14, "bold"), text_color="#7c3aed").pack(side="left", padx=15)

        # About Button
        ctk.CTkButton(self.top_bar, text="About ℹ️", width=80, fg_color="#22222a", hover_color="#33333d", 
                      command=self._open_about).pack(side="right", padx=10, pady=5)
        
        # Theme/Audio Dropdown
        self.theme_var = ctk.StringVar(value="Themes & Audio ▾")
        ctk.CTkOptionMenu(
            self.top_bar, width=160, variable=self.theme_var,
            values=["Reset Theme (Blue)", "Theme: Green", "Set Custom BG Image...", "Select Music...", "Toggle Music (On/Off)"],
            command=self._handle_theme_selection,
            fg_color="#22222a", button_color="#22222a", button_hover_color="#33333d"
        ).pack(side="right", padx=0, pady=5)

        # --- Sidebar ---
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color="#13131a")
        self.sidebar.grid(row=1, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        ctk.CTkLabel(self.sidebar, text="CONFIGURATION", font=("Arial", 10, "bold"), text_color="#555566", anchor="w").pack(padx=20, pady=(20, 5), fill="x")
        
        ctk.CTkLabel(self.sidebar, text="Steam Account", text_color="gray", anchor="w", font=("Arial", 11)).pack(padx=20, pady=(5,0), fill="x")
        self.acc_var = ctk.StringVar(value=list(ACCOUNTS.keys())[0])
        ctk.CTkOptionMenu(self.sidebar, variable=self.acc_var, values=list(ACCOUNTS.keys()), fg_color="#2d2d38", button_color="#3f3f4e").pack(padx=20, pady=5, fill="x")

        ctk.CTkLabel(self.sidebar, text="Install Location", text_color="gray", anchor="w", font=("Arial", 11)).pack(padx=20, pady=(15,0), fill="x")
        ctk.CTkButton(self.sidebar, text="Browse Folder...", command=self._select_path, fg_color="#2d2d38", hover_color="#3f3f4e").pack(padx=20, pady=5, fill="x")
        self.lbl_path_status = ctk.CTkLabel(self.sidebar, text="Path Loaded" if self.save_path else "Path Not Set", 
                                            text_color="#22c55e" if self.save_path else "#ef4444", font=("Arial", 10))
        self.lbl_path_status.pack(pady=0)

        self.lbl_music = ctk.CTkLabel(self.sidebar, text="🎵 No Music Playing", font=("Arial", 10, "italic"), text_color="gray")
        self.lbl_music.pack(side="bottom", pady=10)

        ctk.CTkLabel(self.sidebar, text="Activity Log", text_color="gray", anchor="w", font=("Arial", 11)).pack(padx=20, pady=(20,0), fill="x")
        self.console = ctk.CTkTextbox(self.sidebar, height=150, font=("Consolas", 10), fg_color="#0a0a0e")
        self.console.pack(padx=15, pady=5, fill="x")

        # --- Main Area ---
        self.main_area = ctk.CTkFrame(self, fg_color="transparent") 
        self.main_area.grid(row=1, column=1, sticky="nsew", padx=20, pady=20)

        # Search
        search_frame = ctk.CTkFrame(self.main_area, fg_color="transparent")
        search_frame.pack(fill="x", pady=(0, 15))
        
        self.entry_search = ctk.CTkEntry(search_frame, placeholder_text="Search Wallpaper Engine...", height=45, border_width=0, fg_color="#1e1e2f")
        self.entry_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.entry_search.bind("<Return>", lambda e: self._search(1))
        
        ctk.CTkButton(search_frame, text="Search", width=100, height=45, fg_color="#3b82f6", hover_color="#2563eb", command=lambda: self._search(1)).pack(side="left", padx=5)
        ctk.CTkButton(search_frame, text="Popular 🔥", width=100, height=45, fg_color="#7c3aed", hover_color="#6d28d9", command=lambda: self._fetch_popular(1)).pack(side="left")

        # Progress Bar (Starts hidden or empty)
        self.progress_bar = ctk.CTkProgressBar(self.main_area, height=4, progress_color="#7c3aed")
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(0, 10))

        # List
        self.scroll_frame = ctk.CTkScrollableFrame(self.main_area, label_text="Workshop Items", fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True)

        # Footer
        footer = ctk.CTkFrame(self.main_area, height=60, fg_color="#13131a", corner_radius=15)
        footer.pack(fill="x", pady=(15, 0))
        
        self.lbl_selected = ctk.CTkLabel(footer, text="0 Selected", font=("Roboto", 12, "bold"))
        self.lbl_selected.pack(side="left", padx=20)
        
        pg_frame = ctk.CTkFrame(footer, fg_color="transparent")
        pg_frame.pack(side="left", expand=True)
        ctk.CTkButton(pg_frame, text="<", width=40, command=lambda: self._change_page(-1), fg_color="#2d2d38").pack(side="left", padx=5)
        self.lbl_page = ctk.CTkLabel(pg_frame, text="Page 1", width=60)
        self.lbl_page.pack(side="left")
        ctk.CTkButton(pg_frame, text=">", width=40, command=lambda: self._change_page(1), fg_color="#2d2d38").pack(side="left", padx=5)

        ctk.CTkButton(footer, text="Download Selected 📥", fg_color="#22c55e", hover_color="#16a34a", 
                      height=35, command=self._download).pack(side="right", padx=20)

    # --- About Dialog ---
    def _open_about(self):
        toplevel = ctk.CTkToplevel(self)
        toplevel.title("About")
        toplevel.geometry("400x300")
        toplevel.resizable(False, False)
        
        # Center the window
        toplevel.attributes('-topmost', True)
        
        frame = ctk.CTkFrame(toplevel, fg_color="#111116")
        frame.pack(fill="both", expand=True)
        
        ctk.CTkLabel(frame, text="Wallpaper Engine\nDownloader", font=("Roboto", 20, "bold"), text_color="#7c3aed").pack(pady=(40, 10))
        ctk.CTkLabel(frame, text="Version 1.1", text_color="gray").pack()
        ctk.CTkLabel(frame, text="Made by HackSucks on GitHub :3", font=("Arial", 12)).pack(pady=20)
        
        ctk.CTkButton(frame, text="Close", command=toplevel.destroy, width=100).pack(pady=20)

        # Easter Egg Image
        try:
            # We load this in a separate thread so the dialog opens instantly
            def load_egg():
                try:
                    res = requests.get(EASTER_EGG_URL, timeout=3)
                    if res.status_code == 200:
                        img_data = io.BytesIO(res.content)
                        pil_img = Image.open(img_data)
                        # Resize for the corner
                        ctk_img = ctk.CTkImage(pil_img, size=(60, 80))
                        
                        # Use root.after to update UI safely
                        self.after(0, lambda: self._place_egg(frame, ctk_img))
                except: pass
            
            threading.Thread(target=load_egg, daemon=True).start()
        except: pass

    def _place_egg(self, parent, image):
        # Place at bottom right
        lbl = ctk.CTkLabel(parent, text="", image=image)
        lbl.place(relx=1.0, rely=1.0, anchor="se", x=-5, y=-5)

    # --- Background Handling ---
    def _handle_theme_selection(self, choice):
        self.theme_var.set("Themes & Audio ▾") 
        if choice == "Reset Theme (Blue)":
            ctk.set_default_color_theme("dark-blue")
            self._reset_bg()
        elif choice == "Theme: Green":
            ctk.set_default_color_theme("green")
            self._reset_bg()
        elif choice == "Set Custom BG Image...":
            path = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg")])
            if path: self._set_background(path)
        elif choice == "Select Music...":
            if not AUDIO_AVAILABLE: return messagebox.showerror("Error", "Pygame not installed.")
            path = filedialog.askopenfilename(filetypes=[("Audio", "*.mp3;*.wav")])
            if path: self._play_music(path)
        elif choice == "Toggle Music (On/Off)":
            self._toggle_music()

    def _set_background(self, path):
        try:
            self.raw_bg_image = Image.open(path)
            self._update_bg_image()
            self.sidebar.configure(fg_color="#13131aa0") # Transparent sidebar
            self._log(f"Background set.")
        except Exception as e:
            self._log(f"BG Error: {e}")

    def _on_resize(self, event):
        # Debounce/Check if it's the main window resizing
        if self.raw_bg_image and event.widget == self:
            # We only update if dimensions changed significantly to save resources
            # Or just let CTkImage handle it if we set it large enough.
            # Here we just re-call update
            self._update_bg_image()

    def _update_bg_image(self):
        if not self.raw_bg_image: return
        # Get current window size
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 100 or h < 100: return # Startup noise
        
        # Create image filling the space
        bg_image = ctk.CTkImage(light_image=self.raw_bg_image, dark_image=self.raw_bg_image, size=(w, h))
        self.bg_frame.configure(image=bg_image)

    def _reset_bg(self):
        self.raw_bg_image = None
        self.bg_frame.configure(image=None)
        self.sidebar.configure(fg_color="#13131a")

    # --- Audio ---
    def _play_music(self, path):
        if not AUDIO_AVAILABLE: return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play(-1)
            self.music_playing = True
            self.lbl_music.configure(text=f"Now Playing: {os.path.basename(path)[:20]}...", text_color="#22c55e")
        except Exception as e:
            self._log(f"Music Error: {e}")

    def _toggle_music(self):
        if not AUDIO_AVAILABLE: return
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.pause()
            self.lbl_music.configure(text="Paused", text_color="yellow")
        else:
            pygame.mixer.music.unpause()
            self.lbl_music.configure(text="Playing", text_color="#22c55e")

    # --- Core Logic ---
    def _log(self, msg):
        timestamp = datetime.now().strftime("%H:%M")
        self.console.insert("end", f"[{timestamp}] {msg}\n")
        self.console.see("end")

    def _load_state(self, file):
        if os.path.exists(file):
            with open(file) as f: return f.read().strip()
        return None

    def _select_path(self):
        path = filedialog.askdirectory()
        if path:
            self.save_path = path
            self.lbl_path_status.configure(text="Path Set", text_color="#22c55e")
            with open('path.cfg', 'w') as f: f.write(path)

    def _search(self, page):
        self.page = page
        self.lbl_page.configure(text=f"Page {page}")
        q = self.entry_search.get()
        url = f"https://steamcommunity.com/workshop/browse/?appid=431960&searchtext={q}&browsesort=textsearch&section=readytouseitems&p={page}"
        self._start_scrape(url)

    def _fetch_popular(self, page):
        self.page = page
        self.lbl_page.configure(text=f"Page {page}")
        url = f"https://steamcommunity.com/workshop/browse/?appid=431960&browsesort=totaluniquesubscribers&section=readytouseitems&p={page}"
        self._start_scrape(url)

    def _start_scrape(self, url):
        for w in self.scroll_frame.winfo_children(): w.destroy()
        self.items.clear()
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        
        def run():
            try:
                self._log("Fetching data...")
                soup = BeautifulSoup(requests.get(url).text, 'html.parser')
                rows = soup.find_all('div', class_='workshopItem')
                
                for r in rows:
                    link = r.find('a', class_='ugc')['href']
                    self.items.append({
                        'id': re.search(r'id=(\d+)', link).group(1),
                        'title': r.find('div', class_='workshopItemTitle').text.strip(),
                        'author': r.find('div', class_='workshopItemAuthorName').text.strip(),
                        'preview': r.find('img', class_='workshopItemPreviewImage')['src'],
                        'selected': 0
                    })
                self.after(0, self._render_items)
            except Exception as e:
                self.after(0, lambda: self._log(f"Error: {e}"))
            finally:
                self.after(0, lambda: self.progress_bar.stop())
        
        threading.Thread(target=run, daemon=True).start()

    def _render_items(self):
        self.progress_bar.set(0) # Reset bar
        self._log(f"Loaded {len(self.items)} items.")
        if not self.items:
            ctk.CTkLabel(self.scroll_frame, text="No results found.").pack(pady=20)
            return

        for item in self.items:
            card = WorkshopCard(self.scroll_frame, item, self._update_count)
            card.pack(fill="x", pady=5, padx=5)
        self._update_count()

    def _change_page(self, delta):
        new_page = max(1, self.page + delta)
        if new_page != self.page:
            if self.entry_search.get(): self._search(new_page)
            else: self._fetch_popular(new_page)

    def _update_count(self):
        c = sum(1 for i in self.items if i['selected'])
        self.lbl_selected.configure(text=f"{c} Selected")

    def _download(self):
        targets = [i for i in self.items if i['selected']]
        if not targets: return self._log("❌ No items selected.")
        if not self.save_path: return self._log("❌ Set Install Path first.")
        
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0)
        
        def run():
            self._log(f"Starting batch download ({len(targets)} files)...")
            pwd = base64.b64decode(ACCOUNTS[self.acc_var.get()]).decode('utf-8')
            
            # Locate executable
            exe_name = "DepotDownloaderMod.exe"
            base_path = sys._MEIPASS if hasattr(sys, '_MEIPASS') else os.path.dirname(__file__)
            exe_path = os.path.join(base_path, "DepotdownloaderMod", exe_name)
            if not os.path.exists(exe_path): exe_path = exe_name 

            step = 1.0 / len(targets)
            current_progress = 0.0

            for t in targets:
                final_dir = os.path.join(self.save_path, "projects", "myprojects", t['id'])
                cmd = [
                    exe_path, 
                    '-app', '431960', 
                    '-pubfile', t['id'], 
                    '-verify-all', 
                    '-username', self.acc_var.get(), 
                    '-password', pwd, 
                    '-dir', final_dir
                ]
                
                self._log(f"📥 Downloading: {t['title']}...")
                
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                
                proc = subprocess.run(cmd, capture_output=True, text=True, startupinfo=startupinfo)
                
                if proc.returncode == 0:
                    self._log(f"✅ Success: {t['title']}")
                else:
                    self._log(f"❌ Failed: {t['title']} (Code {proc.returncode})")
                
                current_progress += step
                self.after(0, lambda p=current_progress: self.progress_bar.set(p))
            
            self._log("✨ Batch completed!")
            self.after(0, lambda: self.progress_bar.set(1))

        threading.Thread(target=run, daemon=True).start()

if __name__ == "__main__":
    app = UltimateDownloader()
    app.mainloop()