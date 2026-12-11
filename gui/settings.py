"""Settings window: no more hand-editing .env. Opened by the Settings button or 'Jarvis settings'."""
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from core import config, utils

BG, PANEL, FG, ACC = "#050a14", "#08111f", "#cfe9f5", "#00e5ff"

GENERAL = [("Your name", "JARVIS_USER", "text"), ("City (weather)", "JARVIS_CITY", "text"),
           ("Language", "JARVIS_LANGUAGE", "choice", list(config.LANGUAGES.values())),
           ("Wake word", "WAKE_WORD", "text"), ("Push-to-talk hotkey", "HOTKEY", "text"),
           ("Speech recognition", "STT_ENGINE", "choice", ["google", "whisper"]),
           ("Whisper model", "WHISPER_MODEL", "choice", ["tiny", "base", "small"]),
           ("Voice engine", "TTS_ENGINE", "choice", ["edge", "system"]),
           ("Theme", "THEME", "choice", config.THEME_NAMES), ("Phone country code", "DEFAULT_COUNTRY_CODE", "text"),
           ("Face login at startup", "FACE_LOGIN", "bool"), ("Lock PIN", "JARVIS_PIN", "secret"),
           ("Morning briefing at startup", "BRIEFING_ON_START", "bool"), ("Start with Windows", "__AUTOSTART__", "bool")]
KEYS = [("Gemini API key (free)", "GEMINI_API_KEY", "secret"), ("Gemini model", "GEMINI_MODEL", "text"),
        ("Groq API key (free)", "GROQ_API_KEY", "secret"), ("Groq model", "GROQ_MODEL", "text"),
        ("OpenAI API key", "OPENAI_API_KEY", "secret"), ("OpenAI model", "OPENAI_MODEL", "text"),
        ("Ollama model (local)", "OLLAMA_MODEL", "text"), ("Ollama URL", "OLLAMA_URL", "text"),
        ("RapidAPI key (news)", "RAPIDAPI_KEY", "secret")]
SERVICES = [("Email address", "EMAIL_ADDRESS", "text"), ("Email app password", "EMAIL_PASSWORD", "secret"),
            ("SMTP server", "SMTP_SERVER", "text"), ("IMAP server", "IMAP_SERVER", "text"),
            ("Google Calendar iCal link", "CALENDAR_ICS_URL", "secret"),
            ("Home Assistant URL", "HOME_ASSISTANT_URL", "text"), ("Home Assistant token", "HOME_ASSISTANT_TOKEN", "secret")]


class SettingsWindow(tk.Toplevel):
    def __init__(self, app, on_save):
        super().__init__(app)
        self.on_save = on_save
        self.title("Jarvis Settings"); self.configure(bg=BG); self.geometry("620x640"); self.resizable(False, False)
        st = ttk.Style(self); st.theme_use("clam")
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TNotebook.Tab", background=PANEL, foreground=FG, padding=(14, 6))
        st.map("TNotebook.Tab", background=[("selected", "#12304a")], foreground=[("selected", ACC)])
        st.configure("TFrame", background=PANEL); st.configure("TLabel", background=PANEL, foreground=FG)
        st.configure("TCheckbutton", background=PANEL, foreground=FG)
        st.configure("TEntry", fieldbackground="#0c1c30", foreground="#e8fbff")
        st.configure("TCombobox", fieldbackground="#0c1c30", foreground="#e8fbff")
        st.configure("TButton", background="#12304a", foreground=ACC, padding=6)
        self.vars = {}
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=8)
        for title, spec in (("General", GENERAL), ("AI & Keys", KEYS), ("Services", SERVICES)):
            f = ttk.Frame(nb, padding=14); nb.add(f, text=title); self._form(f, spec)
        self._devices(nb); self._contacts(nb)
        bar = tk.Frame(self, bg=BG); bar.pack(fill="x", padx=8, pady=(0, 8))
        tk.Button(bar, text="Save", command=self.save, bg=ACC, fg="#001018", relief="flat", padx=22,
                  font=("Segoe UI", 10, "bold"), cursor="hand2").pack(side="right")
        tk.Label(bar, text="AI order: Gemini → Groq → OpenAI → Ollama", bg=BG, fg="#5b7a91",
                 font=("Consolas", 8)).pack(side="left")

    # ---- forms
    def _form(self, parent, spec):
        for r, row in enumerate(spec):
            label, key, kind = row[:3]
            ttk.Label(parent, text=label).grid(row=r, column=0, sticky="w", pady=5, padx=(0, 14))
            if key == "__AUTOSTART__":
                cur = utils.is_autostart()
            else:
                cur = getattr(config, {"JARVIS_USER": "USER_NAME", "JARVIS_CITY": "CITY", "JARVIS_LANGUAGE": "LANGUAGE",
                                       "DEFAULT_COUNTRY_CODE": "COUNTRY_CODE", "JARVIS_PIN": "PIN", "HOME_ASSISTANT_URL": "HA_URL",
                                       "HOME_ASSISTANT_TOKEN": "HA_TOKEN"}.get(key, key), "")
            if kind == "bool":
                v = tk.BooleanVar(value=bool(cur)); ttk.Checkbutton(parent, variable=v).grid(row=r, column=1, sticky="w")
            elif kind == "choice":
                v = tk.StringVar(value=str(cur)); ttk.Combobox(parent, textvariable=v, values=row[3], state="readonly", width=34).grid(row=r, column=1, sticky="w")
            else:
                v = tk.StringVar(value=str(cur)); ttk.Entry(parent, textvariable=v, width=37, show="•" if kind == "secret" else "").grid(row=r, column=1, sticky="w")
            self.vars[key] = v

    def _devices(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="Smart Home"); self.dev_frame = f
        self._render_devices()

    def _render_devices(self):
        f = self.dev_frame
        for w in f.winfo_children(): w.destroy()
        devs = config.load_json("smart_home.json", {})
        ttk.Label(f, text="Tap to control your Home Assistant devices").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        for r, (name, ent) in enumerate(devs.items(), 1):
            ttk.Label(f, text=f"{name}  ({ent})").grid(row=r, column=0, sticky="w", pady=3)
            ttk.Button(f, text="ON", width=6, command=lambda e=ent: self._ha(e, "on")).grid(row=r, column=1, padx=4)
            ttk.Button(f, text="OFF", width=6, command=lambda e=ent: self._ha(e, "off")).grid(row=r, column=2, padx=4)
            ttk.Button(f, text="✕", width=3, command=lambda n=name: self._del_dev(n)).grid(row=r, column=3)
        r = len(devs) + 2
        self.nd, self.ne = tk.StringVar(), tk.StringVar()
        ttk.Entry(f, textvariable=self.nd, width=14).grid(row=r, column=0, sticky="w", pady=12)
        ttk.Entry(f, textvariable=self.ne, width=22).grid(row=r, column=1, columnspan=2, padx=4)
        ttk.Button(f, text="Add", command=self._add_dev).grid(row=r, column=3)
        ttk.Label(f, text="name (e.g. light)  /  entity (e.g. light.living_room)").grid(row=r + 1, column=0, columnspan=4, sticky="w")

    def _add_dev(self):
        if self.nd.get().strip() and self.ne.get().strip():
            d = config.load_json("smart_home.json", {}); d[self.nd.get().strip().lower()] = self.ne.get().strip()
            config.save_json("smart_home.json", d); self._render_devices()

    def _del_dev(self, name):
        d = config.load_json("smart_home.json", {}); d.pop(name, None); config.save_json("smart_home.json", d); self._render_devices()

    def _ha(self, ent, state):
        if not (config.HA_URL and config.HA_TOKEN):
            return messagebox.showinfo("Smart Home", "Add your Home Assistant URL and token in the Services tab, then Save.")
        def go():
            try: utils.smart_home_call(ent, state)
            except Exception as e: messagebox.showerror("Smart Home", f"Failed: {e}")
        threading.Thread(target=go, daemon=True).start()

    def _contacts(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="Contacts"); self.con_frame = f
        self._render_contacts()

    def _render_contacts(self):
        f = self.con_frame
        for w in f.winfo_children(): w.destroy()
        cons = config.load_json("contacts.json", {})
        ttk.Label(f, text="Used for WhatsApp and email commands").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        for r, (n, c) in enumerate(cons.items(), 1):
            ttk.Label(f, text=n.title()).grid(row=r, column=0, sticky="w", pady=2)
            ttk.Label(f, text=f"{c.get('phone', '')}  {c.get('email', '')}").grid(row=r, column=1, sticky="w", padx=8)
            ttk.Button(f, text="✕", width=3, command=lambda k=n: self._del_con(k)).grid(row=r, column=2)
        r = len(cons) + 2
        self.cv = [tk.StringVar() for _ in range(3)]
        for i, (v, w) in enumerate(zip(self.cv, (12, 16, 22))):
            ttk.Entry(f, textvariable=v, width=w).grid(row=r, column=i, pady=12, padx=2)
        ttk.Button(f, text="Add", command=self._add_con).grid(row=r, column=3)
        ttk.Label(f, text="name  /  phone (+91…)  /  email").grid(row=r + 1, column=0, columnspan=4, sticky="w")

    def _add_con(self):
        n, p, e = (v.get().strip() for v in self.cv)
        if n:
            d = config.load_json("contacts.json", {}); d[n.lower()] = {"phone": p, "email": e}
            config.save_json("contacts.json", d); self._render_contacts()

    def _del_con(self, k):
        d = config.load_json("contacts.json", {}); d.pop(k, None); config.save_json("contacts.json", d); self._render_contacts()

    # ---- save
    def save(self):
        values = {}
        for k, v in self.vars.items():
            if k == "__AUTOSTART__":
                try: utils.set_autostart(v.get())
                except Exception: pass
            else:
                values[k] = ("true" if v.get() else "false") if isinstance(v, tk.BooleanVar) else v.get().strip()
        config.update(values)
        self.on_save()
        self.destroy()
