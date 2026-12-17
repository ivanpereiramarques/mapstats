"""Exercise the real language menu with an isolated INI file and fresh imports."""
import importlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.pop("MAPSTATS_LANGUAGE", None)
from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QSettings
from qgis.PyQt.QtWidgets import QMenu, QMessageBox


def verify(settings):
    from geo_zonal import i18n
    assert i18n.ENGLISH and i18n.translate("Mean") == "Mean"
    for code, label in (("pt_BR", "Média"), ("en", "Mean")):
        parent = QMenu()
        actions = i18n.add_languages(parent)
        assert {a.text() for a in actions} == {"English", "Português (Brasil)"}
        assert [lang for a,lang in actions.items() if a.isChecked()] == [i18n.LANGUAGE]
        choice = next(a for a,k in actions.items() if k == code)
        with patch.object(QMessageBox, "information") as notice:
            i18n.save_language(parent, actions[choice])
            assert notice.call_count == 1
        settings.sync()
        assert settings.allKeys() == [i18n.LANGUAGE_KEY]
        importlib.reload(i18n)
        assert i18n.LANGUAGE == code and i18n.translate("Mean") == label
        assert i18n.translate("Granito Serra do Carambei") == "Granito Serra do Carambei"
        assert i18n.DECIMAL == ("." if code == "en" else ",")
        assert i18n.CSV_DELIMITER == ("," if code == "en" else ";")
    print("Default English, menu, persistence, Portuguese and English OK")


def verify_appearance(settings):
    from geo_zonal.style import Appearance, DEFAULTS, STYLE_KEY
    with patch("geo_zonal.style.QSettings", return_value=settings):
        for raw in ("{", "null", "[]", '{"opt":true}', '{"items":{"x":null}}', '{"order":[[]]}'):
            settings.setValue(STYLE_KEY, raw)
            assert Appearance({}).opt == DEFAULTS
            assert settings.value(STYLE_KEY) == raw
        good = Appearance({}, load=False)
        good.opt["columns"] = 7
        good.remember()
        assert Appearance({}).opt["columns"] == 7
        assert Appearance({}, load=False).opt == DEFAULTS
    print("Malformed layout fallback and valid preference round-trip OK")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
        app = QgsApplication([], False, tmp)
        app.initQgis()
        prefs = QSettings(str(Path(tmp)/"test.ini"), QSettings.Format.IniFormat)
        with patch("qgis.PyQt.QtCore.QSettings", return_value=prefs):
            verify(prefs)
            verify_appearance(prefs)
        del prefs
        app.exitQgis()
