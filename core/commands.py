"""All Jarvis skills. Each handler returns the text to speak (or None to fall back to AI)."""
import re, os, sys, ast, math, time, shutil, operator, platform, smtplib, subprocess, webbrowser
import datetime as dt
import xml.etree.ElementTree as ET
from email.message import EmailMessage
import requests
from . import config

REGISTRY, PRIORITY = [], []   # PRIORITY (extras + plugins) is checked before the built-in REGISTRY
CANONICAL = """volume up | volume down | mute | pause video | next song | previous song | take screenshot | click my photo
open <app or website> | search <topic> on google | search <topic> on youtube | play <song> on youtube | wikipedia <topic>
weather in <city> | latest news | what time is it | calculate <expression> | type <text> | scroll up | scroll down
new tab | close tab | minimize | maximize | switch window | refresh desktop | lock the computer | shutdown system | restart system
remind me to <task> in <N> minutes | set a timer for <N> minutes | set an alarm for <time> | list reminders
send whatsapp message | send email | read my emails | add event | what's on my calendar | recommend music
turn on <device> | turn off <device> | briefing | translate <text> to <language> | go to sleep | stop typing"""
OS = platform.system()  # Windows / Darwin / Linux


def command(*patterns, first=False):
    """Register a skill. first=True puts it ahead of the built-ins (used by extras and plugins)."""
    def deco(fn):
        target = PRIORITY if first else REGISTRY
        for p in patterns:
            target.append((re.compile(p, re.I), fn))
        return fn
    return deco


def normalize(text):
    text = text.strip()
    return re.sub(r"\b(new|next|previous|close|close the|reopen) tap\b", r"\1 tab", text, flags=re.I)  # mishearing fix


def match(text):
    """First (handler, regex-match) for text, or None."""
    for rx, fn in PRIORITY + REGISTRY:
        m = rx.search(text)
        if m:
            return fn, m
    return None


def split_chain(text):
    return [p.strip() for p in re.split(r"\s*(?:,?\s+and then\s+|,?\s+then\s+|,?\s+and also\s+|,?\s+and\s+|,\s+)\s*", text) if p.strip()]


def _run(j, text):
    for rx, fn in PRIORITY + REGISTRY:
        m = rx.search(text)
        if m:
            r = fn(j, m, text)
            if r is not None:
                return r
    return None


def dispatch(j, text):
    """Run a command. 'Louder and play lofi' runs as two commands when every part is understood."""
    text = normalize(text)
    parts = split_chain(text)
    if len(parts) > 1 and all(match(p) for p in parts):
        replies = [r for r in (_run(j, p) for p in parts) if r]
        return " ".join(replies) or "Done."
    return _run(j, text)


def pag():
    import pyautogui
    pyautogui.FAILSAFE = True
    return pyautogui


def arg(m):
    return next((g for g in m.groups() if g), "").strip()


# ======================= System / meta =================================
@command(r"\b(go to sleep|sleep mode|sleep now)\b")
def _sleep(j, m, t):
    j.sleeping = True
    return "Going to sleep. Say wake up when you need me."


@command(r"\b(exit|quit|goodbye|bye bye|shut ?down jarvis)\b")
def _exit(j, m, t):
    j.say("Goodbye. Shutting down my systems.")
    j.emit("quit")
    j.stop()
    return ""


@command(r"\b(help|what can you do|your features|your commands)\b")
def _help(j, m, t):
    return ("I can search Google, YouTube and Wikipedia, read news and weather, calculate, send WhatsApp "
            "messages and emails, take photos and screenshots, control volume, media, windows and Chrome, "
            "draw in Paint, type for you, manage your calendar, recognise your face, control smart-home "
            "devices, recommend music, and answer any question.")


@command(r"\b(who are you|your name)\b")
def _who(j, m, t):
    return "I'm Jarvis, your personal desktop voice assistant."


@command(r"\b(?:switch|change|set)\s+(?:the\s+)?language\s+to\s+(\w+)")
def _lang(j, m, t):
    name = m.group(1).lower()
    code = config.LANGUAGES.get(name)
    if not code:
        return f"I don't support {name} yet. Try: " + ", ".join(config.LANGUAGES)
    j.set_language(code)
    return f"Language switched to {name.title()}."


import random

@command(r"^\W*(?:hey |hello |hi |hi there |good (?:morning|afternoon|evening))\W*(?:jarvis|jervis)?\W*$")
def _hello(j, m, t):
    return random.choice([f"Hello {config.USER_NAME}! How can I help?", "Hi there! What can I do for you?"])


@command(r"\bhow are you\b|\bhow'?s it going\b")
def _howareyou(j, m, t):
    return random.choice(["All systems running smoothly, thank you. How are you?",
                          "I'm doing great and ready to help. What's on your mind?"])


@command(r"\b(?:thank you|thanks|thank u)\b")
def _thanks(j, m, t):
    return random.choice(["You're welcome!", "Anytime.", "Happy to help."])


@command(r"\b(?:tell me a joke|joke)\b")
def _joke(j, m, t):
    return random.choice([
        "Why do programmers prefer dark mode? Because light attracts bugs.",
        "I would tell you a UDP joke, but you might not get it.",
        "There are 10 kinds of people: those who understand binary and those who don't.",
        "Why did the developer go broke? He used up all his cache."])


@command(r"\b(?:what(?:'s| is) the time|what time is it|tell me the time|current time|time now)\b|^\s*(?:the )?time\??\s*$")
def _time(j, m, t):
    return "It's " + dt.datetime.now().strftime("%I:%M %p").lstrip("0")


@command(r"\b(?:today'?s date|what(?:'s| is) the date|what day is (?:it|today)|the date today)\b")
def _date(j, m, t):
    return "Today is " + dt.datetime.now().strftime("%A, %d %B %Y")


# ======================= Information ===================================
WMO = {0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "foggy", 48: "foggy",
       51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
       65: "heavy rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
       81: "rain showers", 82: "violent showers", 95: "a thunderstorm", 96: "a thunderstorm", 99: "a thunderstorm"}


@command(r"\bweather(?:\s+(?:in|at|for)\s+([a-zA-Z ]+))?")
def _weather(j, m, t):
    city = (m.group(1) or config.CITY).strip()
    try:
        g = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                         params={"name": city, "count": 1}, timeout=10).json()["results"][0]
        w = requests.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": g["latitude"], "longitude": g["longitude"],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m"},
            timeout=10).json()["current"]
        return (f"In {g['name']}, it's {round(w['temperature_2m'])} degrees Celsius with "
                f"{WMO.get(w['weather_code'], 'mixed conditions')}. Feels like "
                f"{round(w['apparent_temperature'])}, wind {round(w['wind_speed_10m'])} kilometres per hour.")
    except Exception:
        return f"I couldn't fetch the weather for {city} right now."


@command(r"\b(?:latest |top |today'?s )?news\b|\bheadlines\b")
def _news(j, m, t):
    titles = []
    try:
        if config.RAPIDAPI_KEY:
            r = requests.get(f"https://{config.RAPIDAPI_NEWS_HOST}/top-headlines",
                             headers={"X-RapidAPI-Key": config.RAPIDAPI_KEY,
                                      "X-RapidAPI-Host": config.RAPIDAPI_NEWS_HOST},
                             params={"country": "IN", "lang": "en"}, timeout=12)
            titles = [a["title"] for a in r.json().get("data", [])[:5]]
        if not titles:
            r = requests.get("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", timeout=12)
            titles = [i.findtext("title").rsplit(" - ", 1)[0] for i in ET.fromstring(r.content).iter("item")][:5]
    except Exception:
        return "I couldn't reach the news service."
    return "Here are the top headlines. " + " ... ".join(f"{i}. {x}" for i, x in enumerate(titles, 1))


@command(r"\bwikipedia\s+(.+)", r"\bsearch\s+(.+?)\s+on\s+wikipedia")
def _wiki(j, m, t):
    q = arg(m)
    try:
        import wikipedia
        return wikipedia.summary(q, sentences=2)
    except Exception:
        return f"I couldn't find a clear Wikipedia article for {q}."


# ======================= Calculator ====================================
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg}


def _ev(n):
    if isinstance(n, ast.Expression): return _ev(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS: return _OPS[type(n.op)](_ev(n.left), _ev(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS: return _OPS[type(n.op)](_ev(n.operand))
    raise ValueError("bad expression")


def _calc(expr):
    e = expr.lower()
    for a, b in (("multiplied by", "*"), ("divided by", "/"), ("times", "*"), ("plus", "+"), ("minus", "-"),
                 ("into", "*"), ("over", "/"), ("power", "**"), ("mod", "%"), ("x", "*"), ("×", "*"),
                 ("÷", "/"), ("^", "**"), ("to the", "")):
        e = e.replace(a, b)
    e = re.sub(r"[^0-9+\-*/%.() ]", "", e).strip()
    val = _ev(ast.parse(e, mode="eval"))
    return int(val) if float(val).is_integer() else round(val, 4)


@command(r"\b(?:calculate|compute|calculator)\s+(.+)",
         r"\bwhat(?:'s| is)\s+([\d.\s]+\s*(?:plus|minus|times|divided by|multiplied by|x|\+|-|\*|/|power)\s*[\d.\s+\-*/x]+)")
def _calculate(j, m, t):
    try:
        return f"The answer is {_calc(arg(m))}."
    except Exception:
        return "Sorry, I couldn't work that calculation out."


# ======================= Capture =======================================
def _stamp():
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


@command(r"\b(click|take|capture|snap)\b.*\b(photo|picture|selfie|pic)\b", r"\bclick my (photo|picture)\b")
def _photo(j, m, t):
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return "I can't access the camera."
        j.say("Say cheese.")
        for _ in range(15):
            cap.read(); time.sleep(0.05)
        ok, frame = cap.read()
        cap.release()
        if not ok:
            return "The camera didn't return an image."
        path = config.PHOTOS_DIR / f"photo_{_stamp()}.jpg"
        cv2.imwrite(str(path), frame)
        return "Photo saved in the data photos folder."
    except ImportError:
        return "Please install opencv-python to use the camera."


@command(r"\bscreen ?shot\b")
def _screenshot(j, m, t):
    path = config.SHOTS_DIR / f"screenshot_{_stamp()}.png"
    pag().screenshot(str(path))
    return "Screenshot saved in the data screenshots folder."


# ======================= Messaging =====================================
def _contact(name, key):
    c = config.load_json("contacts.json", {}).get(name.lower().strip())
    return c.get(key) if c else None


@command(r"\bwhats ?app\b")
def _whatsapp(j, m, t):
    who = j.ask("Who should I message? Say a saved contact name or the phone number.")
    if not who:
        return "Cancelled."
    num = _contact(who, "phone") or re.sub(r"[^\d+]", "", who)
    if len(re.sub(r"\D", "", num)) < 8:
        return "I couldn't find that contact. Add it to data contacts dot json."
    if not num.startswith("+"):
        num = config.COUNTRY_CODE + num.lstrip("0")
    msg = j.ask("What's the message?")
    if not msg:
        return "Cancelled."
    import pywhatkit
    pywhatkit.sendwhatmsg_instantly(num, msg, wait_time=15, tab_close=True, close_time=3)
    return "WhatsApp message sent."


@command(r"\b(?:send|write|compose)\b.*\be-?mail\b")
def _email(j, m, t):
    if not (config.EMAIL_ADDRESS and config.EMAIL_PASSWORD):
        return "Email isn't set up yet. Add your address and app password to the dot env file."
    to = j.ask("Who is the recipient?")
    addr = _contact(to, "email")
    if not addr:
        addr = re.sub(r"\s+", "", to.lower().replace(" at the rate ", "@").replace(" at ", "@").replace(" dot ", "."))
    if "@" not in addr:
        return "That doesn't look like a valid email address."
    subject = j.ask("What's the subject?")
    body = j.ask("What should the email say?")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = config.EMAIL_ADDRESS, addr, subject or "(no subject)"
    msg.set_content(body or "")
    try:
        with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT, timeout=20) as s:
            s.starttls(); s.login(config.EMAIL_ADDRESS, config.EMAIL_PASSWORD); s.send_message(msg)
        return "Email sent."
    except Exception:
        return "I couldn't send the email. Please check your email settings."


# ======================= Media / volume ================================
@command(r"\b(pause|resume|play|stop)\s+(?:the\s+)?(?:video|music|song|media|playback)\b")
def _playpause(j, m, t):
    pag().press("playpause"); return "Done."


@command(r"\bnext (?:song|track|video)\b")
def _next(j, m, t):
    pag().press("nexttrack"); return "Next track."


@command(r"\b(?:previous|last) (?:song|track|video)\b")
def _prev(j, m, t):
    pag().press("prevtrack"); return "Previous track."


@command(r"\b(?:volume up|increase (?:the )?volume|louder|raise (?:the )?volume)\b")
def _volup(j, m, t):
    pag().press("volumeup", presses=5); return "Volume increased."


@command(r"\b(?:volume down|decrease (?:the )?volume|quieter|lower (?:the )?volume)\b")
def _voldown(j, m, t):
    pag().press("volumedown", presses=5); return "Volume decreased."


@command(r"\b(?:mute|unmute)\b")
def _mute(j, m, t):
    pag().press("volumemute"); return "Done."


# ======================= Power =========================================
def _power(action):
    if OS == "Windows":
        cmd = {"shutdown": ["shutdown", "/s", "/t", "15"], "restart": ["shutdown", "/r", "/t", "15"],
               "cancel": ["shutdown", "/a"], "lock": ["rundll32.exe", "user32.dll,LockWorkStation"]}[action]
    elif OS == "Darwin":
        cmd = {"shutdown": ["osascript", "-e", 'tell app "System Events" to shut down'],
               "restart": ["osascript", "-e", 'tell app "System Events" to restart'],
               "cancel": ["true"], "lock": ["pmset", "displaysleepnow"]}[action]
    else:
        cmd = {"shutdown": ["shutdown", "-h", "+1"], "restart": ["shutdown", "-r", "+1"],
               "cancel": ["shutdown", "-c"], "lock": ["loginctl", "lock-session"]}[action]
    subprocess.Popen(cmd)


@command(r"\bcancel (?:the )?(?:shutdown|restart)\b")
def _cancel_power(j, m, t):
    _power("cancel"); return "Cancelled."


@command(r"\b(?:shut ?down|power off|turn off)\s+(?:the\s+|my\s+)?(?:system|computer|pc|laptop)\b", r"^\s*shut ?down\s*$")
def _shutdown(j, m, t):
    if not j.confirm("Are you sure you want to shut down the system?"):
        return "Shutdown cancelled."
    _power("shutdown")
    return "Shutting down in 15 seconds. Say cancel shutdown to abort."


@command(r"\b(?:restart|reboot)\b")
def _restart(j, m, t):
    if not j.confirm("Are you sure you want to restart the system?"):
        return "Restart cancelled."
    _power("restart")
    return "Restarting in 15 seconds. Say cancel restart to abort."


@command(r"\block (?:the |my )?(?:system|computer|pc|laptop|screen)\b")
def _lock(j, m, t):
    _power("lock"); return "Locking the system."


# ======================= Desktop / windows / Chrome ====================
@command(r"\brefresh (?:the )?desktop\b")
def _refresh_desktop(j, m, t):
    p = pag(); p.hotkey("win", "d"); time.sleep(0.6); p.press("f5"); return "Desktop refreshed."


@command(r"\b(?:show|go to) (?:the )?desktop\b|\bminimi[sz]e all\b")
def _desktop(j, m, t):
    pag().hotkey("win", "d"); return "Showing the desktop."


WINDOW = {r"minimi[sz]e": ("win", "down"), r"maximi[sz]e": ("win", "up"),
          r"close (?:the )?(?:window|app|application)": ("alt", "f4"),
          r"(?:switch|change) (?:the )?window|alt tab": ("alt", "tab")}


@command(*[r"\b" + k + r"\b" for k in WINDOW])
def _window(j, m, t):
    for k, keys in WINDOW.items():
        if re.search(k, t, re.I):
            pag().hotkey(*keys); return "Done."


CHROME = {r"new tab": ("ctrl", "t"), r"close (?:the )?tab": ("ctrl", "w"), r"next tab": ("ctrl", "tab"),
          r"previous tab": ("ctrl", "shift", "tab"), r"reopen (?:the )?(?:closed )?tab": ("ctrl", "shift", "t"),
          r"(?:chrome )?history": ("ctrl", "h"), r"refresh (?:the )?page|reload": ("f5",),
          r"go back": ("alt", "left"), r"go forward": ("alt", "right"), r"bookmark(?: this)?": ("ctrl", "d"),
          r"zoom in": ("ctrl", "+"), r"zoom out": ("ctrl", "-"), r"full ?screen": ("f11",),
          r"downloads": ("ctrl", "j")}


@command(r"\b(?:open |start )?(?:chrome )?incognito\b")
def _incognito(j, m, t):
    try:
        if OS == "Windows": subprocess.Popen("start chrome --incognito", shell=True)
        elif OS == "Darwin": subprocess.Popen(["open", "-a", "Google Chrome", "--args", "--incognito"])
        else: subprocess.Popen(["google-chrome", "--incognito"])
        return "Opening an incognito window."
    except Exception:
        return "I couldn't launch Chrome."


@command(*[r"\b" + k + r"\b" for k in CHROME])
def _chrome(j, m, t):
    for k, keys in CHROME.items():
        if re.search(r"\b" + k + r"\b", t, re.I):
            pag().hotkey(*keys); return "Done."


@command(r"\bscroll (up|down)\b")
def _scroll(j, m, t):
    pag().scroll(600 if m.group(1).lower() == "up" else -600); return ""


@command(r"\bdraw\s+(?:a\s+)?(square|circle|triangle|star)?.*\bpaint\b", r"\bpaint\b.*\bdraw\s+(?:a\s+)?(square|circle|triangle|star)")
def _paint(j, m, t):
    shape = (arg(m) or "square").lower()
    _launch("paint")
    time.sleep(4)
    p = pag(); w, h = p.size(); cx, cy, r = w // 2, h // 2 + 40, 140
    pts = {"square": [(-r, -r), (r, -r), (r, r), (-r, r), (-r, -r)],
           "triangle": [(0, -r), (r, r), (-r, r), (0, -r)],
           "circle": [(int(r * math.cos(a / 20 * 2 * math.pi)), int(r * math.sin(a / 20 * 2 * math.pi))) for a in range(21)],
           "star": [(int(r * math.cos(k * 4 * math.pi / 5 - math.pi / 2)), int(r * math.sin(k * 4 * math.pi / 5 - math.pi / 2))) for k in range(6)]}[shape]
    p.moveTo(cx + pts[0][0], cy + pts[0][1]); p.mouseDown()
    for x, y in pts[1:]:
        p.moveTo(cx + x, cy + y, duration=0.25)
    p.mouseUp()
    return f"I drew a {shape} in Paint."


# ======================= Typing ========================================
@command(r"\b(?:start )?(?:voice|dictation) typing\b|\bstart typing\b")
def _dictate(j, m, t):
    j.say("Voice typing on. Say stop typing to finish.")
    time.sleep(2)  # let the user focus the target window
    while j.running:
        s = j.listen(8, 20)
        if not s:
            continue
        if "stop typing" in s.lower():
            break
        pag().write(s + " ", interval=0.01)
    return "Voice typing off."


@command(r"^\s*type\s+(.+)")
def _type(j, m, t):
    time.sleep(1.5); pag().write(m.group(1), interval=0.03); return ""


# ======================= Web search / apps =============================
@command(r"\b(?:search|find)\s+(.+?)\s+on\s+youtube", r"\bplay\s+(.+?)\s+on\s+youtube", r"^\s*youtube\s+(.+)")
def _youtube(j, m, t):
    q = arg(m)
    try:
        import pywhatkit; pywhatkit.playonyt(q)
    except Exception:
        webbrowser.open("https://www.youtube.com/results?search_query=" + requests.utils.quote(q))
    return f"Playing {q} on YouTube."


@command(r"\bsearch\s+(.+?)\s+on\s+google", r"^\s*google\s+(.+)", r"\bsearch (?:for )?(.+)")
def _google(j, m, t):
    q = arg(m)
    webbrowser.open("https://www.google.com/search?q=" + requests.utils.quote(q))
    return f"Here's what I found for {q}."


@command(r"^\s*play\s+(.+)")
def _play(j, m, t):
    return _youtube(j, m, t)


SITES = {"youtube": "https://youtube.com", "google": "https://google.com", "gmail": "https://mail.google.com",
         "github": "https://github.com", "whatsapp": "https://web.whatsapp.com", "instagram": "https://instagram.com",
         "facebook": "https://facebook.com", "twitter": "https://x.com", "linkedin": "https://linkedin.com",
         "chatgpt": "https://chat.openai.com", "maps": "https://maps.google.com", "netflix": "https://netflix.com"}
APPS = {
    "Windows": {"chrome": "chrome", "notepad": "notepad", "calculator": "calc", "paint": "mspaint",
                "command prompt": "cmd", "cmd": "cmd", "vs code": "code", "word": "winword", "excel": "excel",
                "powerpoint": "powerpnt", "file explorer": "explorer", "explorer": "explorer",
                "settings": "ms-settings:", "task manager": "taskmgr", "camera": "microsoft.windows.camera:"},
    "Darwin": {"chrome": "Google Chrome", "notepad": "TextEdit", "calculator": "Calculator", "paint": "Preview",
               "vs code": "Visual Studio Code", "word": "Microsoft Word", "excel": "Microsoft Excel",
               "settings": "System Settings", "terminal": "Terminal"},
    "Linux": {"chrome": "google-chrome", "notepad": "gedit", "calculator": "gnome-calculator", "paint": "gimp",
              "vs code": "code", "terminal": "gnome-terminal", "settings": "gnome-control-center"},
}


def _launch(name):
    name = name.lower().strip()
    target = APPS.get(OS, {}).get(name, name)
    try:
        if OS == "Windows":
            subprocess.Popen(f'start "" "{target}"' if target.endswith(":") else f"start {target}", shell=True)
        elif OS == "Darwin":
            subprocess.Popen(["open", "-a", target])
        else:
            subprocess.Popen([target])
        return True
    except Exception:
        return False


@command(r"\b(?:open|launch|start|run)\s+(?:the\s+)?(.+)")
def _open(j, m, t):
    name = m.group(1).strip().lower().rstrip(".")
    name = re.sub(r"\s+(?:app|application|website|site|browser)$", "", name)
    if name in SITES:
        webbrowser.open(SITES[name]); return f"Opening {name}."
    if name in APPS.get(OS, {}) or shutil.which(name):
        return f"Opening {name}." if _launch(name) else f"I couldn't open {name}."
    if re.fullmatch(r"[\w\-]+\.[a-z]{2,}(/\S*)?", name):
        webbrowser.open("https://" + name); return f"Opening {name}."
    return None  # let the AI handle unknown requests


# ======================= Future improvements ===========================
# ---- Calendar
@command(r"\b(?:add|create|schedule)\b.*\b(?:event|meeting|appointment|reminder)\b")
def _cal_add(j, m, t):
    title = j.ask("What's the event?")
    when = j.ask("When is it? For example, tomorrow at 5 PM.")
    if not title:
        return "Cancelled."
    ev = config.load_json("calendar.json", [])
    ev.append({"title": title, "when": when, "created": dt.datetime.now().isoformat(timespec="minutes")})
    config.save_json("calendar.json", ev)
    return f"Added {title}, {when}, to your calendar."


@command(r"\b(?:calendar|schedule|agenda|my events|my meetings)\b")
def _cal_list(j, m, t):
    ev = config.load_json("calendar.json", [])
    if not ev:
        return "Your calendar is empty."
    return "You have: " + "; ".join(f"{e['title']}, {e['when']}" for e in ev[-5:])


# ---- Music recommendation
MOODS = {"happy": ["Happy by Pharrell Williams", "Uptown Funk", "Badtameez Dil"],
         "sad": ["Fix You by Coldplay", "Channa Mereya", "Someone Like You"],
         "focus": ["lofi hip hop beats", "Weightless by Marconi Union", "Interstellar theme"],
         "workout": ["Eye of the Tiger", "Lose Yourself", "Zinda"],
         "relax": ["Weightless", "Kun Faya Kun", "Sunset Lover"]}


@command(r"\b(?:recommend|suggest)\b.*\b(?:music|songs?|playlist)\b")
def _music(j, m, t):
    mood = j.ask("What's your mood? Happy, sad, focus, workout or relax?").lower()
    key = next((k for k in MOODS if k in mood), None)
    if key:
        songs = MOODS[key]
    else:
        songs = [j.ai.ask(f"Suggest one song for someone feeling '{mood}'. Reply with just the title and artist.")]
    if j.confirm(f"I recommend {', '.join(songs)}. Shall I play the first one?"):
        try:
            import pywhatkit; pywhatkit.playonyt(songs[0])
        except Exception:
            webbrowser.open("https://www.youtube.com/results?search_query=" + requests.utils.quote(songs[0]))
        return "Enjoy."
    return "Alright."


# ---- Face recognition (needs: pip install face_recognition)
def _grab():
    import cv2
    cap = cv2.VideoCapture(0)
    for _ in range(15):
        cap.read(); time.sleep(0.05)
    ok, f = cap.read(); cap.release()
    return f[:, :, ::-1] if ok else None


@command(r"\bregister (?:my )?face\b|\bremember (?:my )?face\b")
def _face_reg(j, m, t):
    try:
        import face_recognition, numpy as np
    except ImportError:
        return "Face recognition needs the face recognition package. Run pip install face_recognition."
    name = j.ask("What's your name?").strip().lower() or "owner"
    img = _grab()
    enc = face_recognition.face_encodings(img) if img is not None else []
    if not enc:
        return "I couldn't see a face. Please look at the camera and try again."
    np.save(config.FACES_DIR / f"{name}.npy", enc[0])
    return f"Face registered. Nice to meet you, {name}."


@command(r"\bwho am i\b|\brecogni[sz]e me\b|\bidentify me\b")
def _face_who(j, m, t):
    try:
        import face_recognition, numpy as np
    except ImportError:
        return "Face recognition needs the face recognition package. Run pip install face_recognition."
    files = list(config.FACES_DIR.glob("*.npy"))
    if not files:
        return "No faces registered yet. Say register my face."
    img = _grab()
    enc = face_recognition.face_encodings(img) if img is not None else []
    if not enc:
        return "I can't see anyone clearly."
    for f in files:
        if face_recognition.compare_faces([np.load(f)], enc[0], tolerance=0.5)[0]:
            return f"You are {f.stem.title()}."
    return "I don't recognise you."


# ---- Smart home (Home Assistant REST API)
@command(r"\bturn\s+(on|off)\s+(?:the\s+|my\s+)?(.+)")
def _smart(j, m, t):
    state, dev = m.group(1).lower(), m.group(2).strip().lower()
    devices = config.load_json("smart_home.json", {})
    ent = next((v for k, v in devices.items() if k in dev), None)
    if not (config.HA_TOKEN and config.HA_URL):
        return "Smart home isn't configured. Add your Home Assistant URL and token to the dot env file."
    if not ent:
        return f"I don't know a device called {dev}. Add it to data smart home dot json."
    try:
        r = requests.post(f"{config.HA_URL}/api/services/homeassistant/turn_{state}",
                          headers={"Authorization": f"Bearer {config.HA_TOKEN}"}, json={"entity_id": ent}, timeout=10)
        r.raise_for_status()
        return f"Turned {state} the {dev}."
    except Exception:
        return "I couldn't reach your smart home hub."


# ---- extras & plugins register themselves with first=True
from . import skills_extra  # noqa: E402,F401
