"""Plugin loader: drop a .py file into /plugins and restart (or say 'reload plugins')."""
import importlib.util
from . import config
from .log import log

PLUGIN_DIR = config.BASE_DIR / "plugins"
_loaded = {}


def load_all():
    from . import commands
    n = 0
    for f in sorted(PLUGIN_DIR.glob("*.py")):
        if f.name.startswith("_") or f.name in _loaded:
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _loaded[f.name] = mod; n += 1
        except Exception as e:
            log.error("Plugin %s failed to load: %s", f.name, e)
    return n
