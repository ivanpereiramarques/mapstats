# Building and testing MapStats 0.6.0

This tree contains the full Python source. The folder name geo_zonal and the existing project and settings keys deliberately stay stable across upgrades. The visible plugin name is MapStats. The QGIS installer contains one top-level directory. The source archive additionally includes tests, documentation and the build scripts.

## Local checks

Use the Python interpreter supplied with QGIS and an isolated process. Never run these integration tests inside an active QGIS session. They create synthetic layers and clear their own project. The scripts require NumPy, GDAL/OGR, Matplotlib, SciPy, Shapely 2 or later and openpyxl to run all checks. The packaging script only uses the standard library.

In PowerShell, adjust the interpreter path for each QGIS installation.

```powershell
$pythonQgis = 'C:\Program Files\QGIS 4.2.1\bin\python-qgis.bat'
$env:PYTHONUTF8 = '1'
& $pythonQgis test_language.py
$env:MAPSTATS_LANGUAGE = 'en'
& $pythonQgis test_geozonal.py
$env:MAPSTATS_LANGUAGE = 'pt_BR'
& $pythonQgis test_geozonal.py
Remove-Item Env:\MAPSTATS_LANGUAGE
& $pythonQgis example.py release
& $pythonQgis test_project.py release\MapStats_Example_0.6.0.qgz
& $pythonQgis package.py
```

- **test_language.py** uses a temporary INI file to check the English default and both transitions. It never modifies a user profile.
- **test_geozonal.py** checks panel placement in a simulated main window with a real QGIS map canvas, input calculations, point and raster searches, formulas, all 16 analyses, contact segments, reviews and exports. Set GEO_CHECK to an existing directory to capture test screenshots.
- **example.py** writes a portable English QGZ and a standalone HTML report with seven synthetic analyses. Use QGIS 3.44 to generate the example for both major versions. QGIS 3 can read the layers of a QGIS 4 project while missing its saved project properties.
- **test_project.py** takes the path of a synthetic example, reopens all seven analyses and checks the file hash. It also accepts the older 0.5.2 sample when run on QGIS 4.
- **package.py** checks translations, format placeholders, metadata, license, archive layout and file integrity. Its default destination is release/. Running it again replaces the output files with matching names. The installer is MapStats-0.6.0.zip.

The tests use the real PyQGIS libraries. They do not replace an interactive test of the installed plugin in the target desktop and operating system.

## Languages and persistent data

English strings are in the Python modules. Use translate from i18n.py for interface and report text, and add the matching key to pt_BR.json. Both versions must have the same format placeholders. The language is loaded at startup so an open analysis keeps consistent labels. Formulas use decimal points in either language. Data values, source field identifiers, underlying output field names and stored project keys do not depend on the interface language.

Project reports include copies of the original text, numbers and images. Restore and recalculate to regenerate the report in the current language. Do not use real project files, user profiles or field data as example assets.

## Preparing public metadata later

This build is local. No command contacts GitHub, Zenodo or the QGIS plugin repository. Before a public release, fill in homepage, repository and tracker in geo_zonal/metadata.txt with the actual public links. Check the citation version, authors, license, release date and compatibility. Rebuild the ZIP, verify the links and test the exact release archive. Keep generated archives out of the source tree in Git.
