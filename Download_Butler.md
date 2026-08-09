# Download Butler

A small Windows background utility that automatically sorts files in the
Downloads folder — with a settings GUI, global hotkeys, a mini overlay,
and an undo function.

## What it does

Download Butler watches the Downloads folder and automatically moves new
files into categories, based on rules you define in `config.toml`:

```text
Downloads/
├── Images/
├── Documents/
├── Archives/
├── Installers/
├── Web/
├── Video/
├── Audio/
└── Other/
```

Files are categorized by their file extension. The categories above are
just the default suggestion — add, rename, or remove categories and
extensions freely in `config.toml`, or use the settings GUI
(`DownloadButlerConfig.exe` / `config_gui.py`).

For example:

```text
presentation.pdf
    ↓
Documents/presentation.pdf

screenshot.png
    ↓
Images/screenshot.png

mod.zip
    ↓
Archives/mod.zip
```

Any category can optionally be split into subfolders per extension
(`[subsort]` in `config.toml`), e.g.:

```text
Coding/JS/script.js
Coding/PY/script.py
```

Files with an extension that matches no category go into the configured
"unknown" folder (`Other/` by default), sorted into a subfolder per
extension, e.g. `Other/XYZ/file.xyz`.

## Project structure

```text
src/
├── config.toml          # your settings
├── config_gui.py         # settings GUI source
└── download_butler.py    # main program source
autostart/
├── add_to_autostart.bat
└── remove_from_autostart.bat
build.bat
```

After running `build.bat`, the built `.exe` files and `config.toml` end
up in `dist/`.

## Requirements

Python 3.11+ and these packages:

```powershell
py -m pip install watchdog keyboard
```

(Python 3.10 and earlier also need `pip install tomli`.)

- `watchdog` — watches the Downloads folder for new files.
- `keyboard` — enables the global hotkeys (undo, pause/resume, toggle
  overlay). Without it, Download Butler still works, just without
  hotkeys.

## Configuration

Open `src/config.toml` and change:

```toml
downloads = "C:/Users/YOUR_USERNAME/Downloads"
```

to your actual Downloads folder.

For example:

```toml
downloads = "C:/Users/Tim/Downloads"
```

You can either edit `config.toml` by hand, or use the settings GUI:

```powershell
py src\config_gui.py
```

(or the built `DownloadButlerConfig.exe`). It has tabs for General,
Categories, Subfolders, and Behavior (duplicate handling, stability
checks, log retention, hotkeys, overlay). Save with the button or
**Ctrl+S**.

While Download Butler is already running, saving in the settings GUI
applies the changes automatically within about a second — no restart
needed, except when the Downloads folder itself changes.

### Hotkeys

Hotkeys are set in the settings GUI's Behavior tab — click **"Hotkey
zuweisen"** next to a hotkey, then press the key combination you want;
it's captured and shown live, confirm to apply. No manual typing
required.

Defaults:

| Action | Default hotkey |
|---|---|
| Undo last move | `ctrl+alt+z` |
| Pause / resume sorting | `ctrl+alt+p` |
| Show / hide overlay | `ctrl+alt+o` |

Hotkeys work system-wide, whether or not the Downloads folder window is
focused. They require the `keyboard` package to be installed (see
Requirements).

## Running

Open PowerShell in the `src` folder:

```powershell
py download_butler.py
```

You should see:

```text
================================
       Download Butler
================================

Watching: C:\Users\Tim\Downloads
Press Ctrl+C (or close via Task Manager) to stop.
```

Now download a file and watch what happens.

## The overlay

A small always-on-top mini window appears in the bottom-right corner of
the screen (unless disabled in settings). It can be dragged anywhere,
and shows:

| Button | Action |
|---|---|
| ⏸ / ▶ | Pause / resume sorting |
| ↩ | Undo the last file move |
| × | Hide the overlay (bring it back with the toggle-overlay hotkey) |
| ⏻ | Fully quit Download Butler (asks for confirmation) |

Quitting via the ⏻ button shuts everything down cleanly — the folder
watcher is stopped and all global hotkeys are released — no need to use
Task Manager.

## Important

The program waits until a file stops changing size before moving it.

This prevents it from moving files while they are still being
downloaded.

Temporary browser files such as:

```text
.crdownload
.part
.tmp
```

are ignored.

## Duplicate files

The default behavior is:

```text
report.pdf
report (1).pdf
report (2).pdf
```

This can be changed to `skip` or `overwrite` in `config.toml` or the
settings GUI.

## Undo

Undo restores the most recently moved file to where it came from —
via the ↩ overlay button or the undo hotkey (`ctrl+alt+z` by default).
The restored file stays put for a configurable grace period before
Download Butler sorts it again automatically.

## Logs

Each run writes its own session log to the `logs/` folder next to the
program, named `download_butler_<date>_<time>.log`. Older logs beyond
the configured limit (`max_log_files` in `config.toml`, default 20,
`0` = keep forever) are pruned on startup.

## Building the .exe

With Python installed, run:

```powershell
build.bat
```

This installs `pyinstaller`, `watchdog`, `tomli`, and `keyboard`, then
builds `DownloadButler.exe` (runs silently in the background) and
`DownloadButlerConfig.exe` (settings GUI) into `dist/`, alongside a
copy of `config.toml`.

## Autostart

Do not enable autostart until the program has been tested manually.

Once everything works, run `build.bat`, then use the scripts in
`autostart/`:

- `add_to_autostart.bat` — adds `DownloadButler.exe` to your Windows
  user autostart (registry, no admin rights needed). It starts
  automatically at every login from then on.
- `remove_from_autostart.bat` — removes it again.

Both expect the built `.exe` in `dist/` (i.e. `build.bat` already run)
and stay in the `autostart/` folder — no need to move anything into
`dist/`.

## Future ideas

Possible future features:

- system tray icon
- configurable rules based on file name (not just extension)
- project detection
- notifications
- automatic cleanup of old files
