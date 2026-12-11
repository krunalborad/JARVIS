@echo off
REM Builds dist\Jarvis\Jarvis.exe  (no Python needed on the target PC)
python -m pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name Jarvis ^
  --collect-all edge_tts --collect-all pywhatkit --collect-submodules speech_recognition ^
  --hidden-import pyttsx3.drivers --hidden-import pyttsx3.drivers.sapi5 --hidden-import win32timezone ^
  --add-data "data;data" --add-data "plugins;plugins" --add-data ".env.example;." Jarvis_main.py
echo.
echo Done. Run dist\Jarvis\Jarvis.exe  (copy .env.example to .env next to it, or use Settings).
echo For a one-click installer, open installer.iss in Inno Setup and press Compile.
pause
