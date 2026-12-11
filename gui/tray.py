"""System-tray icon (optional: pip install pystray)."""
def start_tray(app):
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((4, 4, 60, 60), fill=(5, 10, 20, 255), outline=(0, 229, 255, 255), width=4)
    d.ellipse((22, 22, 42, 42), fill=(0, 229, 255, 255))
    menu = pystray.Menu(
        pystray.MenuItem("Show / Hide", lambda: app.call_soon(app.toggle_window), default=True),
        pystray.MenuItem("Talk now", lambda: app.jarvis and app.jarvis.talk_now()),
        pystray.MenuItem("Settings", lambda: app.call_soon(app.open_settings)),
        pystray.MenuItem("Quit", lambda: app.call_soon(app.close)))
    icon = pystray.Icon("Jarvis", img, "J.A.R.V.I.S", menu)
    try:
        icon.run_detached()
    except Exception:
        return None
    return icon
