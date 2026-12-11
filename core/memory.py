"""Long-term memory: the user's name and facts Jarvis was asked to remember."""
from . import config


class Memory:
    def __init__(self):
        d = config.load_json("memory.json", {})
        self.name, self.facts = d.get("name", ""), d.get("facts", [])

    def save(self):
        config.save_json("memory.json", {"name": self.name, "facts": self.facts})

    def add(self, fact):
        if fact not in self.facts:
            self.facts.append(fact); self.save()

    def set_name(self, name):
        self.name = name.strip().title(); self.save()

    def clear(self):
        self.name, self.facts = "", []; self.save()

    def prompt(self):
        return ("Facts the user asked you to remember: " + "; ".join(self.facts) + ". ") if self.facts else ""


memory = Memory()
