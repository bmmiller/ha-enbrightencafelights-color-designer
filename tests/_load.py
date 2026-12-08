"""Load the integration's pure-Python modules without Home Assistant installed."""

import importlib.util
from pathlib import Path
import sys
import types

PKG = "ecd_under_test"
_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "enbrightencafelights_color_designer"

if PKG not in sys.modules:
    package = types.ModuleType(PKG)
    package.__path__ = [str(_DIR)]  # skip __init__.py, which imports Home Assistant
    sys.modules[PKG] = package


def load(name: str):
    full = f"{PKG}.{name}"
    if full in sys.modules:
        return sys.modules[full]
    spec = importlib.util.spec_from_file_location(full, _DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[full] = module
    spec.loader.exec_module(module)
    setattr(sys.modules[PKG], name, module)
    return module
