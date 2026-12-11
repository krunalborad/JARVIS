"""Persistent reminders / alarms / timers (survive restarts)."""
import threading, uuid, datetime as dt
from . import config


class Reminders:
    def __init__(self):
        self.lock = threading.Lock()
        self.items = config.load_json("reminders.json", [])

    def _save(self):
        config.save_json("reminders.json", self.items)

    def add(self, text, due, kind="reminder"):
        with self.lock:
            self.items.append({"id": uuid.uuid4().hex[:6], "text": text, "kind": kind,
                               "due": due.isoformat(timespec="seconds")})
            self._save()

    def pop_due(self):
        now, out, keep = dt.datetime.now(), [], []
        with self.lock:
            for it in self.items:
                (out if dt.datetime.fromisoformat(it["due"]) <= now else keep).append(it)
            if out:
                self.items = keep; self._save()
        return out

    def upcoming(self):
        return sorted(self.items, key=lambda i: i["due"])

    def clear(self):
        with self.lock:
            n = len(self.items); self.items = []; self._save()
        return n


reminders = Reminders()
