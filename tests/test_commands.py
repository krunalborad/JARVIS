"""Run:  python -m unittest discover tests -v"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import commands as c, plugins
from core.utils import parse_when, pick_lang

plugins.load_all()


def name(s):
    m = c.match(c.normalize(s))
    return m[0].__name__ if m else None


class Routing(unittest.TestCase):
    CASES = {
        "open chrome": "_open", "search python on google": "_google", "search ai on youtube": "_youtube",
        "wikipedia albert einstein": "_wiki", "tell me the latest news": "_news", "what's the time": "_time",
        "take screenshot": "_screenshot", "click my photo": "_photo", "volume up": "_volup", "mute": "_mute",
        "pause video": "_playpause", "shutdown system": "_shutdown", "restart system": "_restart",
        "type hello world": "_type", "scroll down": "_scroll", "calculate 25 + 10": "_calculate",
        "send whatsapp message": "_whatsapp", "how are you": "_howareyou", "close the tap": "_chrome",
        "remind me to call mom in 10 minutes": "_remind", "set a timer for 5 minutes": "_timer",
        "set an alarm for 7 am": "_alarm", "remember that I like tea": "_remember",
        "register my face": "_face_reg", "read my emails": "_read_mail", "jarvis settings": "_settings",
        "what's on my calendar": "_calendar", "add an event": "_cal_add", "flip a coin": "coin",
        "stock price of reliance": "_stock", "translate good morning to hindi": "_translate",
        "morning briefing": "_briefing", "turn on the light": "_smart", "battery status": "_sysinfo",
    }

    def test_routes(self):
        for text, fn in self.CASES.items():
            with self.subTest(text=text):
                self.assertEqual(name(text), fn)

    def test_chain(self):
        self.assertEqual(c.split_chain("make it louder and play lofi on youtube"), ["make it louder", "play lofi on youtube"])
        parts = c.split_chain("search cats and dogs on google")
        self.assertFalse(all(c.match(p) for p in parts))  # must NOT be split

    def test_calc(self):
        self.assertEqual(c._calc("25 + 10"), 35)
        self.assertEqual(c._calc("12 times 3"), 36)
        self.assertEqual(c._calc("100 divided by 8"), 12.5)


class Utils(unittest.TestCase):
    def test_when(self):
        due, rest = parse_when("remind me to stretch in 2 hours")
        self.assertIsNotNone(due); self.assertIn("stretch", rest)
        self.assertEqual(parse_when("alarm for 7 am")[0].hour, 7)
        self.assertIsNone(parse_when("no time here")[0])

    def test_lang(self):
        self.assertEqual(pick_lang("वॉल्यूम बढ़ाओ", None, "en-IN"), "hi")
        self.assertEqual(pick_lang("hello", None, "en-IN"), "en")
        self.assertEqual(pick_lang("hola", "es", "en-IN"), "es")


if __name__ == "__main__":
    unittest.main()
