# Changelog

## 0.6.1

- Restore the default layout if the saved appearance settings are unreadable or have an invalid structure. Preserve the saved value until the user saves a layout.
- Use scoped geometry, distance and marker enums and create fields from QMetaType on both QGIS 3.44 and 4.x.
- Keep the same export filename rules in a named function. Statistical calculations and project storage keys are unchanged.

## 0.6.0

- Changed the display name from GeoZonal to MapStats. The package directory, QGIS settings, project keys and boxplot icon are unchanged.
- English is the default language. Brazilian Portuguese is available from **Project → Language** after a QGIS restart.
- Localized the four tabs, 16 analyses, calculator, contextual help, charts, tables, messages, CSV, Excel and HTML output.
- Added stable source IDs to new analysis records to help restore them across languages. Old project records remain readable. Saved report images keep their original language.
- Removed the experimental flag.

## 0.5.2

- Corrected panel placement on compact screens and expanded guidance for interpreting all 16 analyses.

## 0.5.0 to 0.5.1

- Added area profiles, separation power, correlation, sensitivity and heterogeneity.
- Added saved analyses and standalone HTML reports.
