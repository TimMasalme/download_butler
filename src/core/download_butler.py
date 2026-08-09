from pathlib import Path
from datetime import datetime, timedelta
import json
import shutil
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

try:
    import keyboard
    HOTKEY_AVAILABLE = True
except ImportError:
    HOTKEY_AVAILABLE = False

from src.paths import (
    BASE_DIR,
    CONFIG_FILE,
    RELOAD_FLAG,
    LOG_DIR,
    HISTORY_FILE,
    load_config,
)

MAX_HISTORY_ENTRIES = 50

# One log file per session (start to Ctrl+C / exit), named with
# the session's start time.
SESSION_STARTED_AT = datetime.now()
LOG_FILE = LOG_DIR / f"download_butler_{SESSION_STARTED_AT.strftime('%Y-%m-%d_%H-%M-%S')}.log"


def log(message: object = ""):
    """
    Replaces print(). A windowed/no-console .exe has no stdout to
    write to (and print() can crash there), so everything goes to
    a log file instead. Also prints normally when a console *is*
    attached (e.g. running the .py directly for debugging).
    """
    line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  {message}" if message else ""

    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass

    if sys.stdout is not None:
        try:
            print(message)
        except Exception:
            pass


def prune_old_logs(limit: int):
    """
    Delete the oldest session log files once there are more than
    `limit` of them. limit <= 0 means "keep everything".
    """
    if limit <= 0:
        return

    try:
        log_files = sorted(
            LOG_DIR.glob("download_butler_*.log"),
            key=lambda p: p.stat().st_mtime,
        )
    except OSError:
        return

    excess = len(log_files) - limit

    for old_log in log_files[:excess]:
        try:
            old_log.unlink()
        except OSError:
            pass


def apply_config(cfg: dict):
    """
    Populate all the module-level settings derived from config.toml.
    Used both on startup and on a live reload.
    """
    global config, WATCH_FOLDER, RULES, SUBSORT
    global UNKNOWN_FOLDER, DUPLICATE_MODE, STABILITY_CHECKS, STABILITY_DELAY
    global MAX_LOG_FILES
    global UNDO_HOTKEY, UNDO_GRACE_PERIOD, PAUSE_RESUME_HOTKEY, TOGGLE_OVERLAY_HOTKEY
    global OVERLAY_ENABLED, OVERLAY_MARGIN_X, OVERLAY_MARGIN_Y

    config = cfg

    WATCH_FOLDER = Path(cfg["general"]["downloads"]).expanduser()

    RULES = {
        category: {ext.lower() for ext in extensions}
        for category, extensions in cfg["rules"].items()
    }

    SUBSORT = {
        category: bool(enabled)
        for category, enabled in cfg.get("subsort", {}).items()
    }

    behavior = cfg.get("behavior", {})
    UNKNOWN_FOLDER = behavior.get("unknown", "Other")
    DUPLICATE_MODE = behavior.get("duplicate", "rename")
    STABILITY_CHECKS = behavior.get("stability_checks", 3)
    STABILITY_DELAY = behavior.get("stability_delay", 1.0)
    MAX_LOG_FILES = behavior.get("max_log_files", 20)

    hotkeys = cfg.get("hotkeys", {})
    UNDO_HOTKEY = hotkeys.get("undo_move", "ctrl+alt+z")
    UNDO_GRACE_PERIOD = float(hotkeys.get("undo_grace_period", 15))
    PAUSE_RESUME_HOTKEY = hotkeys.get("pause_resume", "ctrl+alt+p")
    TOGGLE_OVERLAY_HOTKEY = hotkeys.get("toggle_overlay", "ctrl+alt+o")

    overlay_cfg = cfg.get("overlay", {})
    OVERLAY_ENABLED = bool(overlay_cfg.get("enabled", True))
    OVERLAY_MARGIN_X = int(overlay_cfg.get("margin_x", 20))
    OVERLAY_MARGIN_Y = int(overlay_cfg.get("margin_y", 20))


config = load_config()
apply_config(config)
prune_old_logs(MAX_LOG_FILES)

# Temporary browser download files. Never touched.
IGNORED_EXTENSIONS = {
    ".crdownload",
    ".part",
    ".tmp",
}

# Files that were just restored by Undo, and when their grace
# period expires. During the grace period, the watcher leaves
# them alone; once it expires, they get sorted again like any
# other new file. Guarded by LOCK_REGISTRY_LOCK since it's touched
# from the watchdog thread, the hotkey thread, and the Tk timer.
LOCKED_FILES: dict[str, datetime] = {}
LOCK_REGISTRY_LOCK = threading.Lock()

# Pause/Resume state. threading.Event is thread-safe by design,
# which matters since it gets flipped from the global hotkey
# thread and read from the watchdog thread.
paused_event = threading.Event()

# The Observer instance, so a config reload can re-point it at a
# new Downloads folder if that setting changed.
observer: Observer | None = None
event_handler: "DownloadHandler | None" = None

# The overlay window (created in main()). None if the overlay
# couldn't be created (e.g. no display available).
overlay_instance: "Overlay | None" = None

# role -> hotkey string currently registered, so a live reload can
# tell what changed and only re-register hotkeys that actually did.
_active_hotkeys: dict[str, str] = {}


def get_category(file_path: Path):
    """
    Return the matching category name for a file, or None
    if no rule matches (i.e. it belongs in the "unknown" bucket).
    """
    extension = file_path.suffix.lower()

    for category, extensions in RULES.items():
        if extension in extensions:
            return category

    return None


def get_extension_subfolder(file_path: Path) -> str:
    extension = file_path.suffix.lower().lstrip(".")
    return extension.upper() if extension else "NO_EXTENSION"


def get_destination_dir(file_path: Path) -> Path:
    category = get_category(file_path)

    if category is not None:
        base_dir = WATCH_FOLDER / category

        if SUBSORT.get(category, False):
            base_dir = base_dir / get_extension_subfolder(file_path)

        return base_dir

    # Unknown extension -> Other/<EXTENSION>/
    return WATCH_FOLDER / UNKNOWN_FOLDER / get_extension_subfolder(file_path)


def wait_until_finished(file_path: Path) -> bool:
    """
    Wait until the file size stops changing.

    This prevents us from moving files while a browser is
    still downloading them.
    """
    previous_size = -1
    stable_count = 0

    for _ in range(60):
        if not file_path.exists():
            return False

        try:
            current_size = file_path.stat().st_size
        except OSError:
            time.sleep(STABILITY_DELAY)
            continue

        if current_size == previous_size:
            stable_count += 1

            if stable_count >= STABILITY_CHECKS:
                return True
        else:
            stable_count = 0
            previous_size = current_size

        time.sleep(STABILITY_DELAY)

    return False


def get_unique_destination(file_path: Path, destination_dir: Path):
    destination_dir.mkdir(parents=True, exist_ok=True)

    destination = destination_dir / file_path.name

    if not destination.exists():
        return destination

    if DUPLICATE_MODE == "skip":
        return None

    if DUPLICATE_MODE == "overwrite":
        return destination

    # Default: rename
    stem = file_path.stem
    suffix = file_path.suffix

    counter = 1

    while True:
        candidate = destination_dir / f"{stem} ({counter}){suffix}"

        if not candidate.exists():
            return candidate

        counter += 1


def move_file(file_path: Path, skip_wait: bool = False) -> bool:
    """
    Core move logic, shared by the live watcher and the startup /
    resume reorganization pass. Returns True if a move happened.
    """
    if not file_path.exists() or not file_path.is_file():
        return False

    if file_path.suffix.lower() in IGNORED_EXTENSIONS:
        return False

    if not skip_wait and not wait_until_finished(file_path):
        log(f"[SKIP] Could not confirm that {file_path.name} is finished.")
        return False

    destination_dir = get_destination_dir(file_path)

    # Already in the right folder - nothing to do. Checking this
    # before touching the duplicate-name logic avoids the file
    # being treated as a "duplicate" of itself.
    if destination_dir == file_path.parent:
        return False

    destination = get_unique_destination(file_path, destination_dir)

    if destination is None:
        log(f"[SKIP] Duplicate: {file_path.name}")
        return False

    original_path = file_path

    try:
        if DUPLICATE_MODE == "overwrite" and destination.exists():
            destination.unlink()

        shutil.move(str(file_path), str(destination))

        rel_destination = destination.relative_to(WATCH_FOLDER)
        log(f"[MOVE] {file_path.name} -> {rel_destination}")

        record_move(original_path, destination)
        return True

    except Exception as e:
        log(f"[ERROR] Could not move {file_path.name}: {e}")
        return False


def sort_file(file_path: Path):
    """
    Live handler entry point. Only reacts to files sitting
    directly in the Downloads root (never to files inside our
    own category/Other subfolders, to avoid reacting to our
    own moves), and waits for the file to finish downloading.
    """
    if not file_path.exists() or not file_path.is_file():
        return

    if file_path.parent != WATCH_FOLDER:
        return

    if is_paused():
        # New files just sit in the root untouched until Resume.
        return

    if is_locked(file_path):
        # Sitting in the grace period after an Undo - leave it alone.
        return

    log(f"[NEW] {file_path.name}")
    move_file(file_path, skip_wait=False)


def reorganize_existing_files():
    """
    Re-evaluate every file already sitting inside Downloads -
    including files already sorted into category/Other folders
    from a previous run, and any files that piled up while
    paused - against the current rules, and move anything that
    doesn't belong where it currently is.
    """
    entries = [p for p in WATCH_FOLDER.rglob("*") if p.is_file()]

    if not entries:
        log("No existing files to sort.")
        log()
        return

    log(f"Checking {len(entries)} existing file(s) against current rules...")

    moved = 0

    for entry in entries:
        if is_locked(entry):
            continue
        if move_file(entry, skip_wait=True):
            moved += 1

    if moved:
        log(f"Reorganized {moved} file(s).")
    else:
        log("Everything is already sorted correctly.")

    log()


# ---------- Pause / Resume ----------

def is_paused() -> bool:
    return paused_event.is_set()


def pause():
    if paused_event.is_set():
        return
    paused_event.set()
    log("[PAUSE] Sorting paused. New and existing files will be left alone until Resume.")
    _refresh_overlay()


def resume():
    if not paused_event.is_set():
        return
    paused_event.clear()
    log("[RESUME] Sorting resumed - catching up on anything that piled up...")
    _refresh_overlay()
    reorganize_existing_files()


def toggle_pause():
    if is_paused():
        resume()
    else:
        pause()


# ---------- Move history / Undo ----------

def load_history() -> list:
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return []


def save_history(history: list):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)
    except OSError:
        pass


def record_move(source: Path, destination: Path):
    """Append a move to the undo history (called from move_file())."""
    history = load_history()
    history.append({
        "source": str(source),
        "destination": str(destination),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    })
    history = history[-MAX_HISTORY_ENTRIES:]
    save_history(history)


def _remove_if_empty(folder: Path):
    """Clean up now-empty category/subsort folders left behind by an undo."""
    try:
        while folder != WATCH_FOLDER and folder.exists() and not any(folder.iterdir()):
            parent = folder.parent
            folder.rmdir()
            folder = parent
    except OSError:
        pass


def lock_file_temporarily(file_path: Path, seconds: float):
    if seconds <= 0:
        return
    unlock_at = datetime.now() + timedelta(seconds=seconds)
    with LOCK_REGISTRY_LOCK:
        LOCKED_FILES[str(file_path)] = unlock_at


def is_locked(file_path: Path) -> bool:
    with LOCK_REGISTRY_LOCK:
        unlock_at = LOCKED_FILES.get(str(file_path))

    if unlock_at is None:
        return False

    if datetime.now() >= unlock_at:
        return False

    return True


def check_expired_locks():
    """
    Called once per Tk timer tick. Any file whose undo grace
    period has run out gets sorted again, same as a brand new
    download would be.
    """
    now = datetime.now()
    expired = []

    with LOCK_REGISTRY_LOCK:
        for key, unlock_at in list(LOCKED_FILES.items()):
            if now >= unlock_at:
                expired.append(key)
                del LOCKED_FILES[key]

    for key in expired:
        file_path = Path(key)
        if file_path.exists() and file_path.is_file() and not is_paused():
            log(f"[UNDO] Grace period over, re-sorting {file_path.name}")
            move_file(file_path, skip_wait=True)


def undo_last_move():
    """
    Hotkey / overlay-button callback. Moves the most recently
    sorted file back to where it came from, then locks it there for
    UNDO_GRACE_PERIOD seconds so the watcher doesn't immediately
    re-sort it. Once that timer runs out, Download Butler sorts it
    again on its own (unless paused).
    """
    history = load_history()

    if not history:
        log("[UNDO] Nothing to undo.")
        return

    entry = history.pop()
    source = Path(entry["source"])
    destination = Path(entry["destination"])

    if not destination.exists():
        log(f"[UNDO] Skipped - {destination.name} is no longer where it was moved to.")
        save_history(history)
        return

    if source.exists():
        log(f"[UNDO] Skipped - {source.name} already exists at the original location.")
        save_history(history)
        return

    try:
        source.parent.mkdir(parents=True, exist_ok=True)

        # Lock BEFORE moving, so the watchdog event fired by the
        # move itself doesn't immediately re-sort the file.
        lock_file_temporarily(source, UNDO_GRACE_PERIOD)

        shutil.move(str(destination), str(source))
        log(
            f"[UNDO] {destination.name} -> back to {source.parent.name}/ "
            f"(will re-sort automatically in {UNDO_GRACE_PERIOD:.0f}s)"
        )

        _remove_if_empty(destination.parent)

    except Exception as e:
        log(f"[UNDO] Error: {e}")
        with LOCK_REGISTRY_LOCK:
            LOCKED_FILES.pop(str(source), None)
    finally:
        save_history(history)


# ---------- Overlay (bottom-right mini window) ----------

class Overlay:
    """
    A small always-on-top, borderless window in the bottom-right
    corner with Pause/Resume and Undo buttons - handy for dumping
    a big batch of mixed files into Downloads: pause, copy
    everything in, resume, and Download Butler sorts it all at once.
    """

    BG = "#1e1e1e"
    FG = "#e6e6e6"
    BTN_BG = "#333333"
    BTN_ACTIVE = "#454545"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Download Butler")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.94)
        except tk.TclError:
            pass
        self.root.configure(bg=self.BG)

        self._visible = True

        self._build_ui()
        self.refresh()
        self._position_bottom_right()

        if not OVERLAY_ENABLED:
            self.hide()

        self._tick()

    def _build_ui(self):
        outer = tk.Frame(self.root, bg=self.BG, padx=8, pady=6)
        outer.pack()

        self.status_var = tk.StringVar()
        status_label = tk.Label(
            outer, textvariable=self.status_var, bg=self.BG, fg=self.FG,
            font=("Segoe UI", 8),
        )
        status_label.pack(anchor="w", pady=(0, 4))

        row = tk.Frame(outer, bg=self.BG)
        row.pack()

        self.pause_button = tk.Button(
            row, text="\u23F8", width=3, relief="flat",
            bg=self.BTN_BG, fg=self.FG, activebackground=self.BTN_ACTIVE,
            command=toggle_pause,
        )
        self.pause_button.pack(side="left", padx=2)

        undo_button = tk.Button(
            row, text="\u21A9", width=3, relief="flat",
            bg=self.BTN_BG, fg=self.FG, activebackground=self.BTN_ACTIVE,
            command=undo_last_move,
        )
        undo_button.pack(side="left", padx=2)

        close_button = tk.Button(
            row, text="\u00D7", width=3, relief="flat",
            bg=self.BTN_BG, fg="#999999", activebackground=self.BTN_ACTIVE,
            command=self.hide,
        )
        close_button.pack(side="left", padx=2)

        quit_button = tk.Button(
            row, text="\u23FB", width=3, relief="flat",
            bg=self.BTN_BG, fg="#e06060", activebackground=self.BTN_ACTIVE,
            command=self.quit_app,
        )
        quit_button.pack(side="left", padx=2)

        # Drag the window anywhere - the buttons themselves keep
        # their own click handlers, so only the background/label
        # areas start a drag.
        for widget in (outer, row, status_label):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._do_drag)

        self._drag_offset = (0, 0)

    def _start_drag(self, event):
        self._drag_offset = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _do_drag(self, event):
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def _position_bottom_right(self):
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        x = screen_w - w - OVERLAY_MARGIN_X
        y = screen_h - h - OVERLAY_MARGIN_Y
        self.root.geometry(f"+{x}+{y}")

    def refresh(self):
        if is_paused():
            self.pause_button.config(text="\u25B6")
            self.status_var.set("Pausiert")
        else:
            self.pause_button.config(text="\u23F8")
            self.status_var.set("Aktiv")

    def show(self):
        self.root.deiconify()
        self._position_bottom_right()
        self._visible = True

    def hide(self):
        self.root.withdraw()
        self._visible = False

    def toggle_visibility(self):
        if self._visible:
            self.hide()
        else:
            self.show()

    def quit_app(self):
        self.root.attributes("-topmost", False)
        if not messagebox.askyesno(
            "Download Butler beenden",
            "Download Butler wirklich vollständig beenden?\n\n"
            "Es werden dann keine Dateien mehr automatisch sortiert,\n"
            "bis du es erneut startest.",
            parent=self.root,
        ):
            self.root.attributes("-topmost", True)
            return
        log("[QUIT] Beendet über Overlay-Button.")
        self.root.destroy()

    def _tick(self):
        # Everything that used to live in the plain time.sleep(1)
        # loop now runs off this Tk timer instead, since the Tk
        # mainloop is what keeps the process alive.
        check_reload_flag()
        check_expired_locks()
        self.root.after(1000, self._tick)


def _refresh_overlay():
    if overlay_instance is not None:
        try:
            # after(0, ...) is the standard way to hand work back to
            # the Tk main thread when called from another thread
            # (here: the global hotkey thread).
            overlay_instance.root.after(0, overlay_instance.refresh)
        except Exception:
            pass


def _toggle_overlay_visibility():
    if overlay_instance is not None:
        try:
            overlay_instance.root.after(0, overlay_instance.toggle_visibility)
        except Exception:
            pass


# ---------- Hotkeys ----------

def _set_hotkey(role: str, hotkey: str, callback):
    """
    Registers `hotkey` for `role`, unregistering whatever was
    previously bound to that role if it changed. No-op if the
    hotkey string didn't change since the last call.
    """
    previous = _active_hotkeys.get(role)

    if previous == hotkey:
        return

    if previous and HOTKEY_AVAILABLE:
        try:
            keyboard.remove_hotkey(previous)
        except (KeyError, ValueError):
            pass

    if not hotkey:
        _active_hotkeys[role] = hotkey
        return

    if not HOTKEY_AVAILABLE:
        log(
            f"[WARN] 'keyboard' package not installed - hotkey for '{role}' "
            f"disabled. Install with: pip install keyboard"
        )
        _active_hotkeys[role] = hotkey
        return

    try:
        keyboard.add_hotkey(hotkey, callback)
        log(f"Hotkey registered: {hotkey} = {role}")
        _active_hotkeys[role] = hotkey
    except Exception as e:
        log(f"[WARN] Could not register hotkey '{hotkey}' for '{role}': {e}")


def register_all_hotkeys():
    _set_hotkey("undo", UNDO_HOTKEY, undo_last_move)
    _set_hotkey("pause_resume", PAUSE_RESUME_HOTKEY, toggle_pause)
    _set_hotkey("toggle_overlay", TOGGLE_OVERLAY_HOTKEY, _toggle_overlay_visibility)


# ---------- Live config reload ----------

def check_reload_flag():
    """
    Called once per Tk timer tick. If the config GUI dropped a
    reload.flag file (on Save), re-read config.toml and apply the
    new settings without restarting the process.
    """
    if not RELOAD_FLAG.exists():
        return

    try:
        RELOAD_FLAG.unlink()
    except OSError:
        pass

    old_watch_folder = WATCH_FOLDER
    old_max_log_files = MAX_LOG_FILES
    old_margin_x, old_margin_y = OVERLAY_MARGIN_X, OVERLAY_MARGIN_Y

    try:
        new_config = load_config()
    except Exception as e:
        log(f"[ERROR] Could not reload config.toml: {e}")
        return

    apply_config(new_config)
    register_all_hotkeys()

    if MAX_LOG_FILES != old_max_log_files:
        prune_old_logs(MAX_LOG_FILES)

    if (OVERLAY_MARGIN_X, OVERLAY_MARGIN_Y) != (old_margin_x, old_margin_y):
        if overlay_instance is not None and overlay_instance.root.state() != "withdrawn":
            overlay_instance.root.after(0, overlay_instance._position_bottom_right)

    if WATCH_FOLDER != old_watch_folder:
        if not WATCH_FOLDER.exists():
            log(f"[ERROR] New Downloads folder does not exist, keeping the old one: {old_watch_folder}")
            reverted = dict(new_config)
            reverted["general"] = {**new_config["general"], "downloads": str(old_watch_folder)}
            apply_config(reverted)
        else:
            log(f"[RELOAD] Downloads folder changed -> {WATCH_FOLDER}")
            if observer is not None and event_handler is not None:
                observer.unschedule_all()
                observer.schedule(event_handler, str(WATCH_FOLDER), recursive=True)
            if not is_paused():
                reorganize_existing_files()

    log("[RELOAD] config.toml reloaded.")


class DownloadHandler(FileSystemEventHandler):

    def on_created(self, event):
        if event.is_directory:
            return

        sort_file(Path(event.src_path))

    def on_moved(self, event):
        # Browsers often finish a download by renaming
        # "file.ext.crdownload" -> "file.ext", which fires
        # a "moved" event instead of a "created" event.
        if event.is_directory:
            return

        sort_file(Path(event.dest_path))


def main():
    global observer, event_handler, overlay_instance

    if not WATCH_FOLDER.exists():
        log(f"[ERROR] Downloads folder does not exist:")
        log(WATCH_FOLDER)
        return

    log("================================")
    log("       Download Butler")
    log("================================")
    log()
    log(f"Watching: {WATCH_FOLDER}")
    log("Press Ctrl+C (or close via Task Manager) to stop.")
    log()

    reorganize_existing_files()
    register_all_hotkeys()

    event_handler = DownloadHandler()

    observer = Observer()
    observer.schedule(
        event_handler,
        str(WATCH_FOLDER),
        recursive=True,
    )

    observer.start()

    try:
        overlay_instance = Overlay()
    except tk.TclError as e:
        # No display available (e.g. headless server) - fall back
        # to the old plain loop so Download Butler still works.
        log(f"[WARN] Could not create overlay window ({e}). Running headless.")
        overlay_instance = None
        try:
            while True:
                time.sleep(1)
                check_reload_flag()
                check_expired_locks()
        except KeyboardInterrupt:
            log("\nStopping...")
        observer.stop()
        observer.join()
        return

    try:
        overlay_instance.root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        log("\nStopping...")
        observer.stop()
        observer.join()
        if HOTKEY_AVAILABLE:
            try:
                keyboard.unhook_all()
            except Exception:
                pass


if __name__ == "__main__":
    main()
