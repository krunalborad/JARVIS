"""Speech in (Google or Whisper, auto language) and speech out (Edge neural voices, system fallback)."""
import os, io, time, asyncio, threading
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import speech_recognition as sr
import pyttsx3
from . import config
from .log import log

VOICES = {"en": "en-IN-PrabhatNeural", "hi": "hi-IN-MadhurNeural", "mr": "mr-IN-ManoharNeural",
          "gu": "gu-IN-NiranjanNeural", "ta": "ta-IN-ValluvarNeural", "bn": "bn-IN-BashkarNeural",
          "es": "es-ES-AlvaroNeural", "fr": "fr-FR-HenriNeural", "de": "de-DE-ConradNeural",
          "ja": "ja-JP-KeitaNeural"}


class Speech:
    def __init__(self, language="en-IN"):
        self.language = language
        self.reply_lang = "en"     # language of the next spoken reply
        self.detected = None       # language detected by Whisper
        self.lock = threading.Lock()
        self.rec = sr.Recognizer()
        self.rec.pause_threshold = 0.8
        self.rec.dynamic_energy_threshold = True
        self._whisper, self._whisper_name, self._mixer = None, None, False
        self.available = False
        try:
            with sr.Microphone() as src:
                self.rec.adjust_for_ambient_noise(src, duration=0.8)
            self.available = True
        except Exception as e:
            log.warning("Microphone unavailable: %s", e)

    def set_language(self, code):
        self.language = code

    # ------------------------------------------------ listening
    def _whisper_text(self, audio):
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            log.warning("faster-whisper not installed; using Google recognition.")
            config.STT_ENGINE = "google"
            return None
        try:
            if self._whisper is None or self._whisper_name != config.WHISPER_MODEL:
                self._whisper = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
                self._whisper_name = config.WHISPER_MODEL
            wav = io.BytesIO(audio.get_wav_data(convert_rate=16000, convert_width=2))
            segs, info = self._whisper.transcribe(wav, vad_filter=True, beam_size=1)
            text = " ".join(s.text for s in segs).strip()
            self.detected = info.language if info.language_probability > 0.5 else None
            return text
        except Exception as e:
            log.error("Whisper failed: %s", e)
            return None

    def listen(self, timeout=5, phrase_limit=10):
        if not self.available:
            return ""
        try:
            with sr.Microphone() as src:
                audio = self.rec.listen(src, timeout=timeout, phrase_time_limit=phrase_limit)
        except sr.WaitTimeoutError:
            return ""
        except Exception as e:
            log.warning("Listen error: %s", e)
            return ""
        self.detected = None
        if config.STT_ENGINE == "whisper":
            text = self._whisper_text(audio)
            if text is not None:
                return text
        try:
            return self.rec.recognize_google(audio, language=self.language).strip()
        except Exception:
            return ""

    # ------------------------------------------------ speaking
    def speak(self, text, lang=None):
        text = (text or "").strip()
        if not text:
            return
        lang = lang or self.reply_lang or "en"
        with self.lock:
            if config.TTS_ENGINE == "edge" and self._speak_edge(text, lang):
                return
            self._speak_system(text, lang)

    def _speak_edge(self, text, lang):
        try:
            import edge_tts, pygame
            path = config.TMP_DIR / f"tts_{time.time_ns()}.mp3"

            async def go():
                await edge_tts.Communicate(text, VOICES.get(lang, VOICES["en"]), rate="+5%").save(str(path))
            asyncio.run(go())
            if not self._mixer:
                pygame.mixer.init(); self._mixer = True
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.unload()
            path.unlink(missing_ok=True)
            return True
        except Exception as e:  # offline / missing package -> fall back to system voice
            log.warning("Edge TTS unavailable (%s); using system voice.", e)
            return False

    def _speak_system(self, text, lang):
        """New engine per sentence: a reused pyttsx3 engine often goes silent after the first call."""
        try:
            eng = pyttsx3.init()
            eng.setProperty("rate", 178)
            voices = eng.getProperty("voices")
            pick = None
            if lang != "en":
                pick = next((v for v in voices if lang in (v.id + v.name + str(getattr(v, "languages", ""))).lower()), None)
            if not pick:
                pick = next((v for v in voices if any(k in v.name.lower() for k in ("david", "mark", "george", "ravi", "male"))), None)
            if pick:
                eng.setProperty("voice", pick.id)
            eng.say(text); eng.runAndWait(); eng.stop(); del eng
        except Exception as e:
            log.error("System TTS error: %s", e)
