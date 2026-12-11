"""Jarvis engine: wake word, push-to-talk, command routing, AI streaming, reminders, face login."""
import re, queue, time, threading
from . import config, commands, utils, plugins
from .speech import Speech
from .ai import AIClient
from .reminders import reminders
from .memory import memory
from .log import log

YES = ("yes", "yeah", "yep", "sure", "confirm", "do it", "proceed", "ok", "okay", "go ahead", "haan", "हाँ", "हां")
ACTION = re.compile(r"^\W*(?:please |can you |could you |jarvis )*(open|play|turn|set|send|increase|decrease|make|start|"
                    r"stop|close|show|take|click|type|scroll|remind|search|lower|raise|mute|call|launch|switch)\b", re.I)


class Jarvis:
    def __init__(self, events: queue.Queue):
        self.events, self.inbox = events, queue.Queue()
        self.running, self.sleeping, self.locked = True, False, False
        self.state = "idle"
        self.speech = Speech(config.LANGUAGE)
        self.ai = AIClient()
        plugins.load_all()

    # ---------------- GUI plumbing
    def emit(self, *a): self.events.put(a)
    def set_state(self, s): self.state = s; self.emit("state", s)
    def idle_state(self): self.set_state("sleeping" if self.sleeping else "idle")

    # ---------------- I/O
    def say(self, text, lang=None):
        text = utils.strip_md(text or "")
        if not text:
            return
        self.emit("log", "jarvis", text)
        self.set_state("speaking")
        self.speech.speak(text, lang)
        self.idle_state()

    def _part(self, text, first):
        text = utils.strip_md(text)
        if text:
            self.emit("log" if first else "logmore", *(("jarvis", text) if first else (text,)))
            self.speech.speak(text)

    def listen(self, timeout=6, limit=12):
        self.set_state("listening")
        text = self.speech.listen(timeout, limit)
        self.idle_state()
        return text

    def ask(self, prompt):
        """Follow-up question, answered by voice or typing."""
        self.say(prompt)
        deadline = time.time() + 40
        while time.time() < deadline and self.running:
            try:
                ans = self.inbox.get_nowait()
                self.emit("log", "user", ans); return ans
            except queue.Empty:
                pass
            if self.speech.available:
                ans = self.listen(6, 15)
                if ans:
                    self.emit("log", "user", ans); return ans
            else:
                time.sleep(0.2)
        return ""

    def confirm(self, prompt):
        return any(w in self.ask(prompt).lower() for w in YES)

    def set_language(self, code):
        self.speech.set_language(code)

    def talk_now(self):
        """Push-to-talk (hotkey / tray): listen without the wake word."""
        self.inbox.put("__LISTEN__")

    def stop(self):
        self.running = False

    # ---------------- processing
    def process(self, text):
        self.emit("log", "user", text)
        if self.locked:
            return self._try_unlock(text)
        self.set_state("thinking")
        self.speech.reply_lang = utils.pick_lang(text, self.speech.detected, config.LANGUAGE)
        try:
            reply = commands.dispatch(self, text)
            if reply is None and self.ai.available() and (self.speech.reply_lang != "en" or ACTION.match(text)):
                canon = self.ai.to_command(text, commands.CANONICAL)  # multilingual / free-form -> command
                if canon and canon.upper() != "NONE" and canon.lower() != text.lower():
                    log.info("Planner: %r -> %r", text, canon)
                    reply = commands.dispatch(self, canon)
            if reply is None:
                return self.chat(text)
            lang = self.speech.reply_lang
            if reply and lang != "en" and self.ai.available() and len(reply) < 400:  # answer in the user's language
                name = next((n for n, c in config.LANGUAGES.items() if c.startswith(lang)), None)
                if name:
                    reply = self.ai.complete(f"Translate into {name.title()}. Output only the translation.", reply) or reply
        except Exception as e:
            log.exception("Command failed: %s", e)
            self.emit("log", "sys", f"Error: {e}")
            reply = "Sorry, I ran into a problem with that."
        self.say(reply)

    def chat(self, text):
        """Stream the AI answer and speak it sentence by sentence."""
        self.set_state("speaking")
        buf, first = "", True
        try:
            for chunk in self.ai.stream(text):
                buf += chunk
                while True:
                    m = re.search(r"[.!?।]+\s", buf)
                    if not m:
                        break
                    self._part(buf[:m.end()], first); first = False
                    buf = buf[m.end():]
            if buf.strip():
                self._part(buf, first)
        except Exception as e:
            log.exception("Chat failed: %s", e)
            self._part("Sorry, something went wrong.", first)
        finally:
            self.idle_state()

    # ---------------- security
    def _try_unlock(self, text):
        m = re.match(r"\s*unlock\s+(\S+)", text, re.I)
        if m and config.PIN and m.group(1) == config.PIN:
            self.locked = False
            return self.say("Unlocked. Welcome back.")
        self.say("Access denied. Say or type unlock followed by your PIN.")

    def face_login(self):
        if not config.FACE_LOGIN:
            return
        try:
            import face_recognition, numpy as np
            from .commands import _grab
        except ImportError:
            log.warning("FACE_LOGIN is on but face_recognition is not installed."); return
        files = list(config.FACES_DIR.glob("*.npy"))
        if not files:
            return
        for _ in range(3):
            img = _grab()
            enc = face_recognition.face_encodings(img) if img is not None else []
            for f in files:
                if enc and face_recognition.compare_faces([np.load(f)], enc[0], tolerance=0.5)[0]:
                    memory.set_name(f.stem)
                    self.say(f"Face recognised. Welcome back, {f.stem.title()}.")
                    return
            time.sleep(1)
        if config.PIN:
            self.locked = True
            self.say("I don't recognise you, so Jarvis is locked. Type unlock followed by your PIN.")
        else:
            self.say("I don't recognise you, but no PIN is set, so I'll stay unlocked.")

    # ---------------- reminders
    def _scheduler(self):
        while self.running:
            for it in reminders.pop_due():
                try:
                    import winsound; winsound.Beep(1000, 400)
                except Exception:
                    pass
                msg = {"timer": "Time's up!", "alarm": "Alarm!"}.get(it["kind"], "Reminder.")
                self.say(f"{msg} {it['text']}".strip())
            time.sleep(1)

    # ---------------- main loop
    def greeting(self):
        h = time.localtime().tm_hour
        part = "morning" if h < 12 else "afternoon" if h < 17 else "evening"
        mic = "" if self.speech.available else " Microphone not found, so typed commands only."
        name = memory.name or config.USER_NAME
        return f"Good {part}, {name}. All systems are online. Say Hey {config.WAKE_WORD.title()} whenever you need me.{mic}"

    def run(self):
        threading.Thread(target=self._scheduler, daemon=True).start()
        self.say(self.greeting())
        self.face_login()
        if config.BRIEFING_ON_START and not self.locked:
            self.process("briefing")
        while self.running:
            try:
                typed = self.inbox.get_nowait()
            except queue.Empty:
                typed = None
            if typed:
                if typed == "__LISTEN__":
                    self.sleeping = False
                    cmd = self.listen(7, 15)
                    if cmd:
                        self.process(cmd)
                elif self.sleeping and "wake" not in typed.lower():
                    self.emit("log", "sys", "Sleeping. Type 'wake up' to resume.")
                else:
                    self.sleeping = False
                    self.process(typed)
                continue
            if not self.speech.available:
                time.sleep(0.2); continue
            heard = self.speech.listen(timeout=3, phrase_limit=8)
            if not heard:
                continue
            low = heard.lower()
            woke = next((w for w in config.WAKE_WORDS if w in low), None)
            rest = low[low.find(woke) + len(woke):].strip(" ,.!?") if woke else ""
            if self.sleeping:
                if "wake up" in low or woke:
                    self.sleeping = False
                    self.say("I'm back online. How can I help?")
                continue
            if not woke:
                continue
            if rest:
                self.process(rest)
            else:
                self.say("Yes?")
                cmd = self.listen(6, 12)
                if cmd:
                    self.process(cmd)
