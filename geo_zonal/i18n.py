"""English source text and optional Brazilian Portuguese translations.

Only translate strings owned by MapStats. QGIS layer names, data values,
formulas and saved identifiers must travel unchanged between languages.
"""
import json
import os
from pathlib import Path

LANGUAGE_KEY = "MapStats/language"
LANGUAGES = {"en": "English", "pt_BR": "Português (Brasil)"}


def preference():
    from qgis.PyQt.QtCore import QSettings
    value = QSettings().value(LANGUAGE_KEY, "en")
    return value if value in LANGUAGES else "en"


def _language():
    # Separate processes can exercise both languages without changing a profile.
    override = os.environ.get("MAPSTATS_LANGUAGE")
    if override:
        return override if override in LANGUAGES else "en"
    try:
        return preference()
    except ImportError:
        return "en"


LANGUAGE = _language()
ENGLISH = LANGUAGE == "en"
DECIMAL = "." if ENGLISH else ","
THOUSANDS = "," if ENGLISH else "."
CSV_DELIMITER = "," if ENGLISH else ";"
_catalog = {}
if not ENGLISH:
    _catalog = json.loads(Path(__file__).with_name("pt_BR.json").read_text(encoding="utf-8"))


def translate(source):
    return _catalog.get(source, source)


def add_languages(menu):
    sub = menu.addMenu(translate("Language"))
    selected = preference()
    actions = {}
    for code, title in LANGUAGES.items():
        action = sub.addAction(title)
        action.setCheckable(True)
        action.setChecked(code == selected)
        actions[action] = code
    return actions


def save_language(parent, code):
    from qgis.PyQt.QtCore import QSettings
    from qgis.PyQt.QtWidgets import QMessageBox
    if code not in LANGUAGES or code == preference():
        return
    QSettings().setValue(LANGUAGE_KEY, code)
    if code != LANGUAGE:
        QMessageBox.information(parent, "MapStats",
            translate("Restart QGIS to apply the MapStats language."))
