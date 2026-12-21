# TF dependency audit

Source-level review: inspected archive filenames, Python import statements,
requirements files and relevant launcher logic. No application was executed,
no private game data was opened, and no application source is redistributed
by Python Essentials. Versions below identify the snapshots available at
the time of this review, not a guarantee of newest upstream releases.

| TF application | Reviewed version | Direct libraries observed in code or declared requirements |
| :--- | :--- | :--- |
| Character Analyzer | 1.1.2 Linux | PySide6, pyqtgraph, beautifulsoup4, openpyxl |
| Analyzer | 1.2.1 Desktop Linux | PySide6, beautifulsoup4, pandas, matplotlib, openpyxl |
| Atlas | 0.9.1 Linux | PySide6, openpyxl, psutil; Pillow (tile generation) |
| Journal | 1.2 Linux | Tkinter, openpyxl, Pillow (map view) |
| Nexus | 1.7 Gyorskeresés | PySide6 |
| Fordulókereső | 2.1.1 Linux | Tkinter, beautifulsoup4, lxml, openpyxl |
| Vagyonanalizátor | 1.2.4 Linux | PySide6 + Addons (QtWebEngine), beautifulsoup4, plotly |
| Spell Manager | 1.3 Linux | PySide6, beautifulsoup4, requests, openpyxl |
| Labyrinth Planner | test 0.7 Linux | PySide6, beautifulsoup4, openpyxl |
| Profile Studio | 1.3 Linux | PySide6 + QtWebEngine, tinycss2 |
| Fordulóletöltő | 1.4 Linux | Tkinter, Playwright + managed Chromium |
| Fordulóletöltő Lite | 1.5.1 Windows buildkit | Playwright, certifi, truststore (source-only supplementary review; Windows build tools excluded) |
| Utasításlap-konvertáló | 1.1 Linux | Tkinter, openpyxl, odfpy |

## Consolidation decisions

- The PySide6 metapackage brings its matching Essentials and Addons,
  so it also covers the separately declared PySide6-Addons requirement.
  Do not install an independent or mismatched Qt binding.
- The common set keeps the stricter observed constraints: PySide6
  6.7–6.x, pyqtgraph 0.13–0.14, Beautiful Soup 4.x, lxml 5–6,
  openpyxl 3.x and Plotly 5.24–6.x.
- NumPy is explicit for the scientific/plotting stack, even though it
  is a dependency of pandas, matplotlib and pyqtgraph.
- Pillow was found in the Atlas tile generator and Journal map view,
  even where older launchers did not list it.
- ODS import needs odfpy, not a second spreadsheet application.
- Tkinter, SQLite, SSL and ZIP are Python/native components, not
  independent PyPI installs. The checker verifies their imports.
- The newest available downloader Lite snapshot is Windows-targeted.
  Its portable Python libraries are included; PyInstaller, Windows-only
  runtime tools and the Windows buildkit are intentionally excluded.
- Playwright's browser binaries are installed separately. QtWebEngine is
  included by PySide6; a system browser does not replace these engines.
- Transitive dependencies (e.g. shiboken6, packaging, soupsieve,
  et-xmlfile, defusedxml) are resolved by pip.

The combined [requirements file](requirements.txt) is intended for
current Linux runtime use, not Android or Windows EXE buildkits.
If a future app introduces a dependency, review its requirements/imports,
update the list and checker, then verify on the target machine.
