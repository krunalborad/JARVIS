"""Animated HUD interface (Tkinter + Pillow): boot splash -> live assistant console."""
import math, time, queue, threading, random
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk
from core import config

BG, PANEL, GRID = "#050a14", "#08111f", "#0c1a2b"
STATE_COL = {"idle": "#00e5ff", "listening": "#39ff88", "thinking": "#ffb300",
             "speaking": "#b388ff", "sleeping": "#4a5d75"}
STATE_TXT = {"idle": "STANDBY  -  SAY \"HEY JARVIS\"", "listening": "LISTENING...",
             "thinking": "PROCESSING...", "speaking": "SPEAKING", "sleeping": "SLEEP MODE  -  SAY \"WAKE UP\""}
SPEED = {"idle": 1.0, "listening": 2.2, "thinking": 5.0, "speaking": 2.8, "sleeping": 0.3}
AMP = {"idle": 4, "listening": 30, "thinking": 14, "speaking": 40, "sleeping": 2}
BOOT_MSGS = ["Initializing neural core", "Loading speech engine", "Calibrating microphone",
             "Connecting AI services", "Mounting skill modules", "Starting interface", "All systems online"]
CHIPS = [("Time", "what time is it"), ("Weather", "weather"), ("News", "latest news"),
         ("Screenshot", "take screenshot"), ("Photo", "click my photo"), ("Help", "help"),
         ("Settings", "__settings__")]
THEMES = {  # "classic" is the original look
    "classic": dict(idle="#00e5ff", listening="#39ff88", thinking="#ffb300", speaking="#b388ff", sleeping="#4a5d75"),
    "ironman": dict(idle="#ff3b3b", listening="#ffc400", thinking="#ff8a00", speaking="#ff7a7a", sleeping="#5a4a4a"),
    "matrix": dict(idle="#00ff66", listening="#b6ff00", thinking="#00ffd5", speaking="#66ff99", sleeping="#3d5a47"),
    "violet": dict(idle="#b388ff", listening="#39ff88", thinking="#ffb300", speaking="#ff80ab", sleeping="#4a5d75"),
}


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def mix(a, b, k):
    ca, cb = rgb(a), rgb(b); k = max(0, min(1, k))
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * k) for x, y in zip(ca, cb))


def glow(color, size=380):
    r, g, b = rgb(color)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    for i in range(size // 2, 0, -2):
        d.ellipse((size / 2 - i, size / 2 - i, size / 2 + i, size / 2 + i),
                  fill=(r, g, b, int(150 * (1 - i / (size / 2)) ** 2.4)))
    return img


class App(tk.Tk):
    W, H = 1120, 700

    def __init__(self):
        super().__init__()
        self.title("J.A.R.V.I.S  -  AI Desktop Assistant")
        x, y = (self.winfo_screenwidth() - self.W) // 2, (self.winfo_screenheight() - self.H) // 2
        self.geometry(f"{self.W}x{self.H}+{x}+{max(y, 0)}")
        self.configure(bg=BG); self.resizable(False, False)
        self.cv = tk.Canvas(self, width=self.W, height=self.H, bg=BG, highlightthickness=0)
        self.cv.pack()
        self.events = queue.Queue(); self.jarvis = None
        self.ui_q = queue.Queue(); self.tray = None; self.settings_win = None
        STATE_COL.update(THEMES.get(config.THEME, THEMES["classic"]))
        self.state, self.t0, self.hud = "idle", time.time(), False
        self.speed, self.amp = 1.0, 4.0
        self.rot = 0.0
        self.bars = [2.0] * 54
        self.glows = {k: ImageTk.PhotoImage(glow(c)) for k, c in STATE_COL.items()}
        self.grid()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(16, self.tick)

    # ---------------- static background ----------------
    def grid(self):
        for x in range(0, self.W, 40): self.cv.create_line(x, 0, x, self.H, fill=GRID, tags="static")
        for y in range(0, self.H, 40): self.cv.create_line(0, y, self.W, y, fill=GRID, tags="static")

    # ---------------- helpers ----------------
    def rings(self, cx, cy, col, t):
        for r, n, sp, w, ext in ((150, 3, 40, 3, 70), (126, 5, -70, 2, 40), (102, 2, 110, 4, 120)):
            for i in range(n):
                s = (self.rot * sp / 40 + i * 360 / n) % 360
                self.cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=s, extent=ext, style="arc",
                                   outline=col, width=w, tags="dyn")
        for i in range(72):  # tick ring
            a = math.radians(i * 5 + self.rot * 0.4)
            r1, r2 = 168, 176 if i % 6 else 184
            self.cv.create_line(cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a),
                                cy + r2 * math.sin(a), fill=mix(BG, col, 0.5 if i % 6 else 0.9), tags="dyn")

    # ---------------- splash ----------------
    def splash(self, t):
        cx, cy, col = self.W // 2, self.H // 2 - 40, STATE_COL["idle"]
        p = min(1.0, t / 5.0)
        self.rot += 3
        self.cv.create_image(cx, cy, image=self.glows["idle"], tags="dyn")
        self.rings(cx, cy, mix(BG, col, min(1, t / 1.2)), t)
        self.cv.create_text(cx, cy - 4, text="J.A.R.V.I.S", fill=mix(BG, "#e8fbff", min(1, t / 1.8)),
                            font=("Segoe UI", 30, "bold"), tags="dyn")
        self.cv.create_text(cx, cy + 34, text="JUST A RATHER VERY INTELLIGENT SYSTEM",
                            fill=mix(BG, col, min(1, max(0, t - 0.8) / 1.5)), font=("Consolas", 9), tags="dyn")
        bx0, bx1, by = cx - 220, cx + 220, self.H - 130
        self.cv.create_rectangle(bx0, by, bx1, by + 6, outline=mix(BG, col, .4), tags="dyn")
        self.cv.create_rectangle(bx0, by, bx0 + 440 * p, by + 6, fill=col, outline=col, tags="dyn")
        msg = BOOT_MSGS[min(len(BOOT_MSGS) - 1, int(p * len(BOOT_MSGS)))]
        self.cv.create_text(cx, by + 28, text=f"{msg}...   {int(p * 100)}%", fill=col, font=("Consolas", 11), tags="dyn")
        if t > 5.4:
            self.build_hud()

    # ---------------- HUD ----------------
    def build_hud(self):
        self.hud = True
        self.cv.delete("dyn")
        f = tk.Frame(self, bg=PANEL, highlightbackground="#12304a", highlightthickness=1)
        self.cv.create_window(700, 70, anchor="nw", width=390, height=480, window=f)
        self.log = tk.Text(f, bg=PANEL, fg="#cfe9f5", bd=0, wrap="word", font=("Segoe UI", 10), padx=12, pady=10,
                           state="disabled", cursor="arrow", spacing3=6)
        self.log.pack(fill="both", expand=True)
        self.log.tag_config("user", foreground="#7fdbff"); self.log.tag_config("jarvis", foreground="#b6ffd8")
        self.log.tag_config("sys", foreground="#ff8a80"); self.log.tag_config("who", foreground="#5b7a91", font=("Consolas", 8))
        inp = tk.Frame(self, bg=BG)
        self.cv.create_window(700, 562, anchor="nw", width=390, height=34, window=inp)
        self.entry = tk.Entry(inp, bg="#0c1c30", fg="#e8fbff", insertbackground="#00e5ff", relief="flat",
                              font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="both", expand=True, ipady=6)
        self.entry.bind("<Return>", lambda e: self.send())
        tk.Button(inp, text="SEND", command=self.send, bg="#00e5ff", fg="#001018", relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=12, cursor="hand2").pack(side="right", fill="y")
        chips = tk.Frame(self, bg=BG)
        self.cv.create_window(700, 606, anchor="nw", width=390, height=30, window=chips)
        for label, cmd in CHIPS:
            tk.Button(chips, text=label, command=lambda c=cmd: self.send(c), bg="#0c1c30", fg="#7fdbff",
                      activebackground="#12304a", activeforeground="#fff", relief="flat",
                      font=("Segoe UI", 8), cursor="hand2").pack(side="left", padx=2, expand=True, fill="both")
        threading.Thread(target=self.boot_jarvis, daemon=True).start()
        from gui.tray import start_tray
        self.tray = start_tray(self)

    def boot_jarvis(self):
        try:
            from core.assistant import Jarvis
            self.jarvis = Jarvis(self.events)
            try:
                import keyboard
                keyboard.add_hotkey(config.HOTKEY, self.jarvis.talk_now)   # push-to-talk from anywhere
            except Exception:
                pass
            self.jarvis.run()
        except Exception as e:
            self.events.put(("log", "sys", f"Failed to start engine: {e}"))

    def draw_hud(self, t):
        col = STATE_COL[self.state]
        cx, cy = 360, 310
        self.speed += (SPEED[self.state] - self.speed) * 0.08
        self.amp += (AMP[self.state] - self.amp) * 0.1
        self.rot += self.speed * 1.4
        # header
        self.cv.create_text(40, 34, anchor="w", text="J.A.R.V.I.S", fill="#e8fbff", font=("Segoe UI", 18, "bold"), tags="dyn")
        self.cv.create_text(190, 38, anchor="w", text="AI DESKTOP ASSISTANT", fill=mix(BG, col, .7), font=("Consolas", 9), tags="dyn")
        self.cv.create_text(self.W - 30, 34, anchor="e", text=time.strftime("%H:%M:%S   %a %d %b %Y").upper(),
                            fill="#7fdbff", font=("Consolas", 11), tags="dyn")
        self.cv.create_line(40, 62, self.W - 40, 62, fill="#12304a", tags="dyn")
        # core
        pulse = 1 + 0.06 * math.sin(t * (3 + self.speed))
        self.cv.create_image(cx, cy, image=self.glows[self.state], tags="dyn")
        self.rings(cx, cy, col, t)
        r = 52 * pulse
        self.cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=mix(BG, col, .25), outline=col, width=2, tags="dyn")
        r2 = 26 * pulse
        self.cv.create_oval(cx - r2, cy - r2, cx + r2, cy + r2, fill=col, outline="", tags="dyn")
        # status pill
        self.cv.create_text(cx, cy + 215, text=STATE_TXT[self.state], fill=col, font=("Consolas", 12, "bold"), tags="dyn")
        # waveform
        x0, bw = 110, 9
        for i in range(len(self.bars)):
            tgt = self.amp * (0.35 + 0.65 * abs(math.sin(t * 4 + i * 0.55) * math.cos(t * 2.3 + i * 0.31))) + 2
            self.bars[i] += (tgt - self.bars[i]) * 0.35
            h = self.bars[i]; x = x0 + i * bw
            self.cv.create_rectangle(x, 640 - h, x + 5, 640 + h, fill=mix(BG, col, .45 + .55 * min(1, h / 40)),
                                     outline="", tags="dyn")
        # side labels
        for k, (lbl, val) in enumerate((("CORE", "ONLINE"), ("MIC", "ACTIVE" if self.mic_ok() else "OFF"),
                                        ("AI", "LINKED"), ("MODE", self.state.upper()))):
            y = 110 + k * 48
            self.cv.create_text(40, y, anchor="w", text=lbl, fill="#5b7a91", font=("Consolas", 9), tags="dyn")
            self.cv.create_text(40, y + 17, anchor="w", text=val, fill=col, font=("Consolas", 11, "bold"), tags="dyn")
        self.cv.create_text(700, 52, anchor="sw", text="CONVERSATION LOG", fill="#5b7a91", font=("Consolas", 9), tags="dyn")

    def mic_ok(self):
        return bool(self.jarvis and self.jarvis.speech.available)

    # ---------------- events ----------------
    def pump(self):
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "state": self.state = ev[1]
                elif ev[0] == "log": self.append(ev[1], ev[2])
                elif ev[0] == "logmore": self.append_more(ev[1])
                elif ev[0] == "settings": self.open_settings()
                elif ev[0] == "quit": self.after(1500, self.close)
        except queue.Empty:
            pass

    def append(self, who, text):
        self.log.config(state="normal")
        label = {"user": "YOU", "jarvis": "JARVIS", "sys": "SYSTEM"}[who]
        self.log.insert("end", f"{label}  {time.strftime('%H:%M')}\n", "who")
        self.log.insert("end", text + "\n", who)
        self.log.config(state="disabled"); self.log.see("end")

    def append_more(self, text):
        """Continue the last Jarvis message (used while an AI answer streams in)."""
        self.log.config(state="normal")
        self.log.insert("end-2c", " " + text, "jarvis")
        self.log.config(state="disabled"); self.log.see("end")

    def call_soon(self, fn):
        self.ui_q.put(fn)

    def toggle_window(self):
        if self.state_is_hidden():
            self.deiconify(); self.lift()
        else:
            self.withdraw()

    def state_is_hidden(self):
        return self.state_str() == "withdrawn"

    def state_str(self):
        return tk.Tk.state(self)

    def open_settings(self):
        from gui.settings import SettingsWindow
        if self.settings_win and self.settings_win.winfo_exists():
            return self.settings_win.lift()
        self.settings_win = SettingsWindow(self, self.settings_saved)

    def settings_saved(self):
        STATE_COL.update(THEMES.get(config.THEME, THEMES["classic"]))
        self.glows = {k: ImageTk.PhotoImage(glow(c)) for k, c in STATE_COL.items()}
        if self.jarvis:
            self.jarvis.set_language(config.LANGUAGE)
            self.events.put(("log", "sys", "Settings saved."))

    def send(self, text=None):
        text = (text or self.entry.get()).strip()
        if text == "__settings__":
            return self.open_settings()
        if text and self.jarvis:
            self.jarvis.inbox.put(text)
        self.entry.delete(0, "end")

    def tick(self):
        t = time.time() - self.t0
        self.cv.delete("dyn")
        try:
            while True: self.ui_q.get_nowait()()
        except queue.Empty:
            pass
        if not self.hud:
            self.splash(t)
        else:
            self.pump(); self.draw_hud(t)
        self.after(33, self.tick)

    def close(self):
        if self.tray:
            try: self.tray.stop()
            except Exception: pass
        if self.jarvis: self.jarvis.stop()
        self.destroy()
