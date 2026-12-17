"""Local build and checks only. No network calls or publishing actions."""
from configparser import ConfigParser
from hashlib import sha256
from pathlib import Path
from string import Formatter
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import ast
import json
import re

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "geo_zonal"
DEV = ["README.md", "LICENSE", "CHANGELOG.md", "CITATION.cff", ".gitignore",
       "DEVELOPMENT.md", "DESENVOLVIMENTO.md", "example.py", "package.py",
       "test_geozonal.py", "test_project.py", "test_language.py"]


def check():
    config = ConfigParser(interpolation=None)
    config.read(PLUGIN / "metadata.txt", encoding="utf-8")
    general = config["general"]
    assert general["name"] == "MapStats" and not general.getboolean("experimental")
    assert general["license"] == "GPL-3.0-only"
    assert general["author"] and "@" in general["email"]
    version = general["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert f'version: "{version}"' in (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert (PLUGIN / general["icon"]).is_file()
    assert (PLUGIN / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    catalog = json.loads((PLUGIN / "pt_BR.json").read_text(encoding="utf-8"))
    fields = lambda s: sorted((k, fmt, c) for _, k, fmt, c in Formatter().parse(s) if k is not None)
    for en, pt in catalog.items():
        assert en.strip() and pt.strip() and fields(en) == fields(pt), en
    for src in sorted(PLUGIN.glob("*.py")):
        tree = ast.parse(src.read_text(encoding="utf-8"), str(src))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("translate", "_t")
                    and node.args and isinstance(node.args[0], ast.Constant)):
                assert node.args[0].value in catalog, (src.name, node.lineno)
    for filename in DEV:
        assert (ROOT / filename).is_file(), filename
    pending = [k for k in ("homepage", "repository", "tracker")
               if not general.get(k, "").startswith("https://")]
    print(f"MapStats {version} / {len(catalog)} English and Portuguese entries")
    if pending:
        print("Local build. Public metadata pending:", ", ".join(pending))
    return version


def build(destination):
    version = check()
    destination.mkdir(parents=True, exist_ok=True)
    plugin_files = sorted(p for p in PLUGIN.iterdir() if p.is_file() and
                          (p.suffix in (".py", ".md", ".txt", ".svg", ".json") or p.name == "LICENSE"))
    for source in (False, True):
        bundle = plugin_files + ([ROOT / f for f in DEV] if source else [])
        name = "MapStats-" + ("source-" if source else "") + version + ".zip"
        path = destination / name
        with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=9) as z:
            for p in bundle:
                z.write(p, p.relative_to(ROOT).as_posix())
        with ZipFile(path) as z:
            assert z.testzip() is None
            assert all(z.read(n) == (ROOT / n).read_bytes() for n in z.namelist())
            assert "geo_zonal/__init__.py" in z.namelist()
            assert "geo_zonal/metadata.txt" in z.namelist()
            if not source:
                assert all(n.startswith("geo_zonal/") for n in z.namelist())
        print(name, path.stat().st_size, sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", default=ROOT/"release")
    build(parser.parse_args().destination)
