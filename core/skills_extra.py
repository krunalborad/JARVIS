"""Advanced skills: reminders, memory, files, stocks, inbox, calendar sync, briefing, translation, system."""
import re, os, imaplib, email, zipfile, shutil, datetime as dt
from email.header import decode_header, make_header
from pathlib import Path
import requests
from . import config, utils
from .commands import command
from .memory import memory
from .reminders import reminders
from .log import log, state


def _num(s):
    return int(s) if s.isdigit() else utils.NUM.get(s.lower(), 0)


# ======================= Jarvis app =======================
@command(r"\bjarvis settings\b|\bassistant settings\b|\bopen preferences\b|\bopen my settings\b", first=True)
def _settings(j, m, t):
    j.emit("settings"); return "Opening settings."


@command(r"\b(?:what went wrong|last error|any errors|show (?:me )?(?:the )?errors)\b", first=True)
def _errors(j, m, t):
    return ("The last error was: " + state["last_error"]) if state["last_error"] else "No errors so far. All good."


@command(r"\breload plugins\b", first=True)
def _plugins(j, m, t):
    from . import plugins
    return f"Loaded {plugins.load_all()} new plugin files."


@command(r"\b(?:forget|clear) (?:our |this )?(?:conversation|chat history)\b", first=True)
def _forget_chat(j, m, t):
    j.ai.forget(); return "Conversation cleared."


@command(r"\block jarvis\b", first=True)
def _lock_jarvis(j, m, t):
    if not config.PIN:
        return "Set a PIN in Jarvis settings first."
    j.locked = True; return "Locked. Type unlock followed by your PIN."


@command(r"\bstart with windows\b|\brun (?:jarvis )?at startup\b", first=True)
def _autostart_on(j, m, t):
    return "I'll start with Windows." if utils.set_autostart(True) else "Startup registration only works on Windows."


@command(r"\b(?:don'?t|do not|stop) start(?:ing)? with windows\b|\bdisable startup\b", first=True)
def _autostart_off(j, m, t):
    utils.set_autostart(False); return "I won't start with Windows."


# ======================= Memory =======================
@command(r"\bmy name is (\w+)", first=True)
def _myname(j, m, t):
    memory.set_name(m.group(1)); return f"Nice to meet you, {memory.name}. I'll remember that."


@command(r"\bremember (?!my face)(?:that )?(.+)", first=True)
def _remember(j, m, t):
    memory.add(m.group(1).strip().rstrip(".")); return "Got it. I'll remember that."


@command(r"\bwhat do you (?:know|remember) about me\b", first=True)
def _recall(j, m, t):
    bits = ([f"Your name is {memory.name}"] if memory.name else []) + memory.facts
    return ("Here's what I know. " + ". ".join(bits) + ".") if bits else "I don't know much about you yet. Tell me to remember something."


@command(r"\bforget everything\b|\bclear (?:my )?memory\b", first=True)
def _forget(j, m, t):
    memory.clear(); return "Memory wiped."


# ======================= Reminders / alarms / timers / pomodoro =======================
@command(r"\b(?:list|show|what are)\b.*\b(?:reminders|alarms|timers)\b", first=True)
def _rem_list(j, m, t):
    items = reminders.upcoming()
    if not items:
        return "You have nothing scheduled."
    return "You have: " + "; ".join(f"{i['text'] or i['kind']}, {utils.fmt_due(dt.datetime.fromisoformat(i['due']))}" for i in items[:6])


@command(r"\b(?:cancel|clear|delete)\b.*\b(?:reminders|alarms|timers)\b", first=True)
def _rem_clear(j, m, t):
    return f"Cleared {reminders.clear()} items."


@command(r"\b(?:start|begin)\s+(?:a\s+)?pomodoro\b", first=True)
def _pomodoro(j, m, t):
    now = dt.datetime.now()
    reminders.add("Focus session finished. Take a five minute break.", now + dt.timedelta(minutes=25), "timer")
    reminders.add("Break over. Back to work!", now + dt.timedelta(minutes=30), "timer")
    return "Pomodoro started. Twenty five minutes of focus, starting now."


@command(r"\b(?:set|start)\s+(?:a\s+|an\s+)?(?:(\w+)\s+(second|minute|hour)s?\s+timer|timer\s+(?:for|of)\s+(\w+)\s*(second|minute|hour)s?)", first=True)
def _timer(j, m, t):
    n, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    k = _num(n)
    if not k:
        return "How long should the timer be?"
    reminders.add("", dt.datetime.now() + dt.timedelta(seconds=k * utils.UNIT[unit]), "timer")
    return f"Timer set for {k} {unit}{'s' if k != 1 else ''}."


@command(r"\b(?:set|create)\s+(?:an?\s+)?alarm\b|\bwake me up\b", first=True)
def _alarm(j, m, t):
    due, _ = utils.parse_when(t)
    if not due:
        return "What time should I set the alarm for?"
    reminders.add("It's time to wake up.", due, "alarm")
    return f"Alarm set for {utils.fmt_due(due)}."


@command(r"\bremind me (?:to |about |that )?(.+)", r"\bset (?:a )?reminder (?:to |for |about )?(.+)", first=True)
def _remind(j, m, t):
    due, rest = utils.parse_when(m.group(1))
    task = re.sub(r"\s+", " ", rest).strip(" ,.") or "your reminder"
    if not due:
        when = j.ask("When should I remind you?")
        due, _ = utils.parse_when(when)
        if not due:
            return "Sorry, I couldn't understand the time."
    reminders.add(task, due)
    return f"Okay, I'll remind you to {task} {utils.fmt_due(due)}."


# ======================= Files & documents =======================
def _find_files(query, limit=5):
    toks = [w for w in re.split(r"\W+", query.lower()) if w]
    hits = []
    for root in (Path.home() / d for d in ("Desktop", "Documents", "Downloads")):
        if not root.exists():
            continue
        base_depth = len(root.parts)
        for dp, dn, fn in os.walk(root):
            if len(Path(dp).parts) - base_depth >= 3:
                dn[:] = []
            dn[:] = [d for d in dn if not d.startswith(".")]
            for f in fn:
                if all(t in f.lower() for t in toks):
                    p = Path(dp) / f
                    try: hits.append((p.stat().st_mtime, p))
                    except OSError: pass
    return [p for _, p in sorted(hits, reverse=True)[:limit]]


def _read_text(p):
    s = p.suffix.lower()
    if s in (".txt", ".md", ".csv", ".json", ".py", ".log"):
        return p.read_text(encoding="utf-8", errors="ignore")
    if s == ".docx":
        xml = zipfile.ZipFile(p).read("word/document.xml").decode("utf-8", "ignore")
        return re.sub(r"<[^>]+>", " ", xml.replace("</w:p>", "\n"))
    if s == ".pdf":
        try:
            from pypdf import PdfReader
            return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:15])
        except ImportError:
            return ""
    return ""


@command(r"\b(?:find|locate|open)\s+(?:my\s+|the\s+)?(.+?)\s+(?:file|document|pdf|docx|spreadsheet)\b", first=True)
def _file_open(j, m, t):
    hits = _find_files(m.group(1))
    if not hits:
        return f"I couldn't find a file matching {m.group(1)}."
    if re.match(r"\s*(?:open)", t, re.I) or len(hits) == 1:
        utils.open_path(hits[0]); return f"Opening {hits[0].name}."
    return "I found: " + ", ".join(h.name for h in hits[:3]) + ". Say open and the file name to launch one."


@command(r"\bsummari[sz]e\s+(?:my\s+|the\s+)?(.+?)\s+(?:file|document|pdf|doc|docx|report)\b", first=True)
def _summarise(j, m, t):
    hits = _find_files(m.group(1))
    if not hits:
        return f"I couldn't find {m.group(1)}."
    text = _read_text(hits[0])
    if not text.strip():
        return f"I can't read {hits[0].suffix} files yet. For PDFs, install pypdf."
    if not j.ai.available():
        return "I need an AI key to summarise documents."
    return j.ai.complete("Summarise this document in 3 short spoken sentences, in the user's language.", text[:7000])


# ======================= Translate =======================
@command(r"\btranslate\s+(.+?)\s+(?:to|into|in)\s+(\w+)\s*$", first=True)
def _translate(j, m, t):
    lang = m.group(2).lower()
    code = config.LANGUAGES.get(lang)
    if not code:
        return f"I don't know {lang}. Try one of: " + ", ".join(config.LANGUAGES)
    if not j.ai.available():
        return "Translation needs an AI key. Add one in Jarvis settings."
    out = j.ai.complete(f"Translate the user's text into {lang.title()}. Output only the translation.", m.group(1))
    j.speech.reply_lang = code.split("-")[0]
    return out


# ======================= Stocks / system =======================
@command(r"\b(?:stock|share) price (?:of|for) (.+)", r"\bprice of (.+?) (?:stock|shares?)\b", first=True)
def _stock(j, m, t):
    h = {"User-Agent": "Mozilla/5.0"}
    try:
        q = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": m.group(1), "quotesCount": 1},
                         headers=h, timeout=10).json()["quotes"][0]
        meta = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{q['symbol']}",
                            params={"interval": "1d", "range": "1d"}, headers=h, timeout=10).json()["chart"]["result"][0]["meta"]
        return f"{q.get('shortname', q['symbol'])} is trading at {meta['regularMarketPrice']} {meta.get('currency', '')}."
    except Exception as e:
        log.warning("Stock lookup failed: %s", e)
        return f"I couldn't get a price for {m.group(1)}."


@command(r"\bbattery\b|\bsystem (?:status|info)\b|\b(?:cpu|ram) usage\b", first=True)
def _sysinfo(j, m, t):
    try:
        import psutil
    except ImportError:
        return "Install psutil to read system status."
    b = psutil.sensors_battery()
    batt = f" Battery is at {round(b.percent)} percent{', charging' if b.power_plugged else ''}." if b else ""
    return f"CPU is at {round(psutil.cpu_percent(interval=0.5))} percent and memory at {round(psutil.virtual_memory().percent)} percent.{batt}"


# ======================= Email inbox =======================
def _hdr(v):
    return str(make_header(decode_header(v or "")))


def _inbox(n=5):
    M = imaplib.IMAP4_SSL(config.IMAP_SERVER)
    M.login(config.EMAIL_ADDRESS, config.EMAIL_PASSWORD)
    M.select("INBOX", readonly=True)
    _, data = M.search(None, "UNSEEN")
    out = []
    for i in data[0].split()[-n:][::-1]:
        _, d = M.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
        msg = email.message_from_bytes(d[0][1])
        sender = _hdr(msg["From"]).split("<")[0].strip().strip('"') or "someone"
        out.append((sender, _hdr(msg["Subject"]) or "no subject"))
    M.logout()
    return out


@command(r"\b(?:read|check|summari[sz]e)\b.*\b(?:e-?mails?|inbox|mail)\b", first=True)
def _read_mail(j, m, t):
    if not (config.EMAIL_ADDRESS and config.EMAIL_PASSWORD):
        return "Email isn't set up. Add your address and app password in Jarvis settings."
    try:
        mails = _inbox()
    except Exception as e:
        log.error("IMAP failed: %s", e)
        return "I couldn't open your inbox. Check your email settings."
    if not mails:
        return "No unread emails. Inbox zero!"
    if re.search(r"summari", t, re.I) and j.ai.available():
        return j.ai.complete("Summarise these unread emails in 2 short spoken sentences.", "\n".join(f"{a}: {s}" for a, s in mails))
    return f"You have {len(mails)} recent unread emails. " + " ".join(f"From {a}: {s}." for a, s in mails[:4])


# ======================= Calendar (local + Google via secret iCal link) =======================
def _ics_events(days=7):
    if not config.CALENDAR_ICS_URL:
        return []
    try:
        txt = re.sub(r"\r?\n[ \t]", "", requests.get(config.CALENDAR_ICS_URL, timeout=15).text)
    except Exception as e:
        log.warning("Calendar fetch failed: %s", e); return []
    now = dt.datetime.now().astimezone()
    out = []
    for blk in txt.split("BEGIN:VEVENT")[1:]:
        s, d = re.search(r"SUMMARY[^:]*:(.*)", blk), re.search(r"DTSTART[^:]*:(\d{8})(?:T(\d{6})(Z)?)?", blk)
        if not (s and d):
            continue
        try:
            t = dt.datetime.strptime(d.group(1) + (d.group(2) or "000000"), "%Y%m%d%H%M%S")
            t = t.replace(tzinfo=dt.timezone.utc).astimezone() if d.group(3) else t.astimezone()
        except ValueError:
            continue
        if now - dt.timedelta(hours=1) <= t <= now + dt.timedelta(days=days):
            out.append((t, s.group(1).strip()))
    return sorted(out)[:8]


@command(r"^(?!.*\b(?:add|create|schedule a|new)\b).*\b(?:calendar|agenda|my events|my meetings|my schedule)\b", first=True)
def _calendar(j, m, t):
    bits = [f"{title} {utils.fmt_due(when)}" for when, title in _ics_events()]
    bits += [f"{e['title']}, {e['when']}" for e in config.load_json("calendar.json", [])[-5:]]
    return ("Coming up: " + "; ".join(bits[:6])) if bits else "Your calendar is clear."


# ======================= Morning briefing =======================
@command(r"\b(?:morning )?briefing\b|\bbrief me\b|\bplan my day\b", first=True)
def _briefing(j, m, t):
    from . import commands
    wx = commands._weather(j, re.search(r"weather(?:\s+in\s+([a-zA-Z ]+))?", "weather"), "weather")
    news = commands._news(j, re.search("news", "news"), "news")
    cal = _calendar(j, None, "calendar")
    rem = _rem_list(j, None, "reminders")
    return f"Here's your briefing. It's {dt.datetime.now():%A, %d %B}. {wx} {cal} {rem} {news}"
