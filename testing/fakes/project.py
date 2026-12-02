"""
Stands in for your settings.py next to main.py, so a local settings.py never leaks into tests.

conftest.py imports it before any code; tests change PROJECT_SETTINGS with monkeypatch.
"""

import sys
import types


PROJECT_SETTINGS = types.ModuleType("settings")
exec("from display_usage.settings import *", PROJECT_SETTINGS.__dict__)
sys.modules["settings"] = PROJECT_SETTINGS
