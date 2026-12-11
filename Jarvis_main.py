"""J.A.R.V.I.S - AI Desktop Voice Assistant. Run:  python Jarvis_main.py"""
import sys

if sys.version_info < (3, 9):
    sys.exit("Python 3.9+ is required.")

try:
    from gui.app import App
except ImportError as e:
    sys.exit(f"Missing dependency: {e}\nRun:  pip install -r requirements.txt")

if __name__ == "__main__":
    App().mainloop()
