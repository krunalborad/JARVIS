"""AI brain: Gemini -> Groq -> OpenAI -> Ollama (local) -> offline. Streams, remembers, multilingual."""
import re, json, datetime as dt
import requests
from . import config
from .memory import memory
from .log import log


def system_prompt():
    return ("You are J.A.R.V.I.S., a polished, slightly witty desktop voice assistant. "
            "Answer in 1-3 short spoken sentences unless the user asks for detail. "
            "No markdown, lists or emojis. Always reply in the same language the user wrote in. "
            f"The user's name is {memory.name or config.USER_NAME}. "
            f"Now: {dt.datetime.now():%A %d %B %Y, %I:%M %p}. " + memory.prompt())


class AIClient:
    def __init__(self):
        raw = config.load_json("history.json", [])
        self.history = [tuple(x) for x in raw][-16:]

    # --- providers -------------------------------------------------
    def providers(self):
        p = []
        if config.GEMINI_API_KEY: p.append(("gemini", self._gemini))
        if config.GROQ_API_KEY:
            p.append(("groq", lambda m: self._compat("https://api.groq.com/openai/v1/chat/completions",
                                                     config.GROQ_API_KEY, config.GROQ_MODEL, m)))
        if config.OPENAI_API_KEY:
            p.append(("openai", lambda m: self._compat("https://api.openai.com/v1/chat/completions",
                                                       config.OPENAI_API_KEY, config.OPENAI_MODEL, m)))
        if config.OLLAMA_MODEL:
            p.append(("ollama", lambda m: self._compat(f"{config.OLLAMA_URL}/v1/chat/completions",
                                                       "ollama", config.OLLAMA_MODEL, m)))
        return p

    def available(self):
        return bool(self.providers())

    @staticmethod
    def _compat(url, key, model, msgs):
        r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, stream=True, timeout=30,
                          json={"model": model, "messages": msgs, "stream": True, "max_tokens": 450})
        r.raise_for_status(); r.encoding = "utf-8"
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            d = line[5:].strip()
            if d == "[DONE]":
                break
            delta = json.loads(d)["choices"][0].get("delta", {}).get("content")
            if delta:
                yield delta

    @staticmethod
    def _gemini(msgs):
        system = next((m["content"] for m in msgs if m["role"] == "system"), "")
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                    for m in msgs if m["role"] != "system"]
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}"
               f":streamGenerateContent?alt=sse&key={config.GEMINI_API_KEY}")
        r = requests.post(url, json={"system_instruction": {"parts": [{"text": system}]}, "contents": contents},
                          stream=True, timeout=30)
        r.raise_for_status(); r.encoding = "utf-8"
        for line in r.iter_lines(decode_unicode=True):
            if line and line.startswith("data:"):
                try:
                    yield json.loads(line[5:])["candidates"][0]["content"]["parts"][0]["text"]
                except (KeyError, IndexError):
                    continue

    @staticmethod
    def _offline(q):
        if re.match(r"\s*(who is|who was|what is|what are|tell me about|define)\b", q, re.I):
            try:
                import wikipedia
                topic = re.sub(r"^\s*(who is|who was|what is|what are|tell me about|define)\s+", "", q, flags=re.I)
                return wikipedia.summary(topic, sentences=2, auto_suggest=False)
            except Exception:
                pass
        return ("I can handle commands offline, but for open conversation I need an AI key. "
                "Open Jarvis settings and add a free Gemini or Groq key.")

    # --- public API ------------------------------------------------
    def stream(self, q, system=None, remember=True):
        msgs = [{"role": "system", "content": system or system_prompt()}]
        if remember:
            msgs += [{"role": r, "content": t} for r, t in self.history]
        msgs.append({"role": "user", "content": q})
        got, out = False, []
        for name, fn in self.providers():
            try:
                for chunk in fn(msgs):
                    got = True; out.append(chunk); yield chunk
                if got:
                    break
            except Exception as e:
                log.warning("AI provider %s failed: %s", name, e)
                if got:
                    break
        if not got:
            txt = self._offline(q); out.append(txt); yield txt
        if remember:
            self.history += [("user", q), ("assistant", "".join(out))]
            self.history = self.history[-16:]
            config.save_json("history.json", self.history)

    def complete(self, system, user):
        return "".join(self.stream(user, system=system, remember=False)).strip()

    def to_command(self, text, canonical):
        """Translate a free-form / non-English request into one canonical command (or NONE)."""
        sys_p = ("You convert a user's request (any language) into ONE command for a desktop assistant. "
                 "Reply with exactly one line using the closest of these command forms, or NONE if the user "
                 "is just chatting or asking a question:\n" + canonical)
        out = self.complete(sys_p, text).splitlines()
        return out[0].strip().strip('"`') if out else "NONE"

    def forget(self):
        self.history = []
        config.save_json("history.json", [])
