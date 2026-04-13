# Python Desktop Sticky Notes

Python + PySide6 desktop notes app (no Node.js required).

## Features

- System tray app, click tray icon to show/hide main window
- Multiple notes, each note in an independent window
- Rich text editor (bold + text color)
- Auto save every 3 seconds
- Note theme colors: yellow / blue / pink / green
- Sidebar list + search
- SQLite local storage
- Import/Export JSON
- Optional WebDAV upload sync
- Startup with Windows toggle
- Basic auto-update check (version URL)

## Setup with Conda

```bash
cd py_sticky_notes
conda env create -f environment.yml
conda activate py-sticky-notes
python run.py
```

## Build EXE

```bash
cd py_sticky_notes
conda activate py-sticky-notes
build.bat
```

Output folder: `py_sticky_notes/dist/PythonDesktopNotes/`

## Notes

- System-level "double click desktop blank area" is not directly supported by standard desktop app APIs.
- Current implementation supports double-click in app area to create note quickly.
- To enable update check, replace URL in `app/main.py`:
  - `version_url = "https://example.com/desktop-notes/version.txt"`
