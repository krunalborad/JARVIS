"""Helpers: language detection, time parsing, autostart, files, smart-home calls."""
import re, os, sys, platform, subprocess, datetime as dt
from pathlib import Path
from . import config

LANG_OK = {"en", "hi", "mr", "gu", "ta", "bn", "es", "fr", "de", "ja"}
NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
       "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "sixty": 60}
UNIT = {"sec": 1, "second": 1, "min": 60, "minute": 60, "hr": 3600, "hour": 3600, "day": 86400}


def detect_script_lang(text):
    for ch in text:
        o = ord(ch)
        if 0x0900 <= o <= 0x097F: return "hi"
        if 0x0980 <= o <= 0x09FF: return "bn"
        if 0x0A80 <= o <= 0x0AFF: return "gu"
        if 0x0B80 <= o <= 0x0BFF: return "ta"
        if 0x3040 <= o <= 0x30FF or 0x4E00 <= o <= 0x9FFF: return "ja"
    return None


def pick_lang(text, detected, language):
    """Language Jarvis should answer (and speak) in."""
    s = detect_script_lang(text)
    if s == "hi" and language.startswith("mr"):
        return "mr"
    if s:
        return s
    if detected:
        d = detected[:2]
        return d if d in LANG_OK else "en"
    code = language.split("-")[0]
    return code if code in ("en", "es", "fr", "de") else "en"


def strip_md(text):
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", text)
    text = re.sub(r"[*`#>]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_when(text):
    """'remind me to call mom in 10 minutes' -> (datetime, 'remind me to call mom'). (None, text) if no time."""
    t, now = text.lower(), dt.datetime.now()
    if re.search(r"\bhalf an hour\b", t):
        return now + dt.timedelta(minutes=30), re.sub(r"\b(?:in|for|after)?\s*half an hour\b", "", t).strip()
    m = re.search(r"\b(?:in|for|after)\s+(\d+(?:\.\d+)?|[a-z]+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)\b", t)
    if m:
        n = float(m.group(1)) if m.group(1).replace(".", "").isdigit() else NUM.get(m.group(1))
        if n:
            secs = n * UNIT[m.group(2).rstrip("s")]
            return now + dt.timedelta(seconds=secs), (t[:m.start()] + t[m.end():]).strip()
    m = re.search(r"\b(?:at|for|by)?\s*(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\b", t) or \
        re.search(r"\b(?:at|by)\s+(\d{1,2}):(\d{2})()\b", t)
    if m:
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if ap == "p" and h < 12: h += 12
        if ap == "a" and h == 12: h = 0
        due = now.replace(hour=h % 24, minute=mi, second=0, microsecond=0)
        if "tomorrow" in t or due <= now:
            due += dt.timedelta(days=1)
        return due, re.sub(r"\btomorrow\b", "", t[:m.start()] + t[m.end():]).strip()
    return None, text


def fmt_due(d):
    day = "today" if d.date() == dt.date.today() else "tomorrow" if d.date() == dt.date.today() + dt.timedelta(days=1) else d.strftime("%d %b")
    return f"{day} at {d.strftime('%I:%M %p').lstrip('0')}"


def open_path(p):
    if platform.system() == "Windows": os.startfile(str(p))
    elif platform.system() == "Darwin": subprocess.Popen(["open", str(p)])
    else: subprocess.Popen(["xdg-open", str(p)])


# ---- start with Windows
def _autostart_cmd():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    py = sys.executable.replace("python.exe", "pythonw.exe")
    return f'"{py}" "{config.BASE_DIR / "Jarvis_main.py"}"'


def set_autostart(enable):
    if platform.system() != "Windows":
        return False
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    try:
        if enable:
            winreg.SetValueEx(key, "Jarvis", 0, winreg.REG_SZ, _autostart_cmd())
        else:
            try: winreg.DeleteValue(key, "Jarvis")
            except FileNotFoundError: pass
    finally:
        winreg.CloseKey(key)
    return True


def is_autostart():
    if platform.system() != "Windows":
        return False
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run")
        winreg.QueryValueEx(key, "Jarvis"); return True
    except OSError:
        return False


def smart_home_call(entity, state):
    import requests
    r = requests.post(f"{config.HA_URL}/api/services/homeassistant/turn_{state}",
                      headers={"Authorization": f"Bearer {config.HA_TOKEN}"}, json={"entity_id": entity}, timeout=10)
    r.raise_for_status()
