"""
Download Butler - Config GUI

A small tkinter app to edit config.toml without touching the
raw file by hand. Run it via src/utils/run_config_gui.py.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from src.paths import (
    CONFIG_FILE,
    RELOAD_FLAG,
    DUPLICATE_MODES,
    load_config,
)


# ---------- Visual theme ----------
#
# One dark palette, applied once via ttk.Style, used everywhere -
# window background, cards, inputs, buttons. Keeps the whole app
# visually consistent without repeating colors at every call site.

PALETTE = {
    "bg": "#1c1e26",
    "surface": "#242732",
    "surface_alt": "#2c303d",
    "border": "#3a3f4f",
    "text": "#e8e9ee",
    "muted": "#9195a6",
    "accent": "#5b8def",
    "accent_hover": "#6f9bf3",
    "accent_pressed": "#4a76d1",
    "danger": "#e0605f",
}

FONT_BASE = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_HEADING = ("Segoe UI", 12, "bold")
FONT_MONO = ("Consolas", 10)


def _apply_style(root: tk.Tk):
    p = PALETTE
    root.configure(bg=p["bg"])

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=p["bg"], foreground=p["text"], font=FONT_BASE)

    style.configure("TFrame", background=p["bg"])
    style.configure("Card.TFrame", background=p["surface"])

    style.configure("TLabel", background=p["bg"], foreground=p["text"])
    style.configure("Card.TLabel", background=p["surface"], foreground=p["text"])
    style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"])
    style.configure("CardMuted.TLabel", background=p["surface"], foreground=p["muted"])
    style.configure("Heading.TLabel", background=p["bg"], foreground=p["text"], font=FONT_HEADING)
    style.configure("CardHeading.TLabel", background=p["surface"], foreground=p["text"], font=FONT_HEADING)

    style.configure(
        "TLabelframe", background=p["surface"], bordercolor=p["border"],
        darkcolor=p["surface"], lightcolor=p["surface"], relief="solid", borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label", background=p["surface"], foreground=p["text"], font=FONT_BOLD
    )

    style.configure(
        "TNotebook", background=p["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0)
    )
    style.configure(
        "TNotebook.Tab", background=p["bg"], foreground=p["muted"],
        padding=(10, 5), font=("Segoe UI", 9), borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["surface_alt"])],
        foreground=[("selected", p["accent"])],
        expand=[("selected", (0, 0, 0, 0))],
    )

    style.configure(
        "TButton", background=p["surface_alt"], foreground=p["text"],
        padding=(12, 7), borderwidth=0, focuscolor=p["surface_alt"], font=FONT_BASE,
    )
    style.map(
        "TButton",
        background=[("active", p["border"]), ("pressed", p["border"])],
    )

    style.configure(
        "Accent.TButton", background=p["accent"], foreground="#ffffff",
        padding=(14, 8), borderwidth=0, focuscolor=p["accent"], font=FONT_BOLD,
    )
    style.map(
        "Accent.TButton",
        background=[("active", p["accent_hover"]), ("pressed", p["accent_pressed"])],
    )

    style.configure(
        "Flat.TButton", background=p["surface"], foreground=p["muted"],
        padding=(9, 5), borderwidth=0, focuscolor=p["surface"],
    )
    style.map(
        "Flat.TButton",
        background=[("active", p["surface_alt"])],
        foreground=[("active", p["text"])],
    )

    style.configure(
        "Outline.TButton", background=p["surface"], foreground=p["accent"],
        padding=(10, 5), borderwidth=1, relief="solid",
        bordercolor=p["border"], focuscolor=p["surface"], font=FONT_BASE,
    )
    style.map(
        "Outline.TButton",
        background=[("active", p["surface_alt"])],
        bordercolor=[("active", p["accent"])],
    )

    style.configure(
        "TEntry", fieldbackground=p["surface_alt"], foreground=p["text"],
        insertcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"],
        darkcolor=p["border"], borderwidth=1, padding=6,
    )
    style.map("TEntry", bordercolor=[("focus", p["accent"])])

    style.configure(
        "TCombobox", fieldbackground=p["surface_alt"], background=p["surface_alt"],
        foreground=p["text"], arrowcolor=p["muted"], bordercolor=p["border"],
        lightcolor=p["border"], darkcolor=p["border"], borderwidth=1, padding=6,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p["surface_alt"])],
        foreground=[("readonly", p["text"])],
        bordercolor=[("focus", p["accent"])],
    )
    root.option_add("*TCombobox*Listbox.background", p["surface_alt"])
    root.option_add("*TCombobox*Listbox.foreground", p["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    style.configure(
        "TSpinbox", fieldbackground=p["surface_alt"], foreground=p["text"],
        arrowcolor=p["muted"], bordercolor=p["border"], lightcolor=p["border"],
        darkcolor=p["border"], borderwidth=1, padding=6, insertcolor=p["text"],
    )
    style.map("TSpinbox", bordercolor=[("focus", p["accent"])])

    style.configure(
        "TCheckbutton", background=p["bg"], foreground=p["text"],
        focuscolor=p["bg"], padding=(2, 4),
    )
    style.map("TCheckbutton", foreground=[("active", p["text"])])
    style.configure(
        "Card.TCheckbutton", background=p["surface"], foreground=p["text"],
        focuscolor=p["surface"], padding=(2, 4),
    )

    style.configure("TSeparator", background=p["border"])

    return style


class ScrollableFrame(ttk.Frame):
    """A vertically scrollable container.

    Put widgets into `.body` instead of directly into the frame you'd
    normally pack them into. A scrollbar appears automatically once the
    content is taller than the visible area (e.g. window resized down),
    and the mouse wheel scrolls while hovering over it.
    """

    def __init__(self, parent):
        super().__init__(parent)
        p = PALETTE

        canvas = tk.Canvas(self, bg=p["bg"], highlightthickness=0, bd=0)
        vbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")

        self.body = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=self.body, anchor="nw")

        def _on_body_configure(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(event):
            canvas.itemconfig(window_id, width=event.width)

        self.body.bind("<Configure>", _on_body_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _scroll(delta):
            canvas.yview_scroll(delta, "units")

        def _on_mousewheel(event):
            _scroll(-1 if event.delta > 0 else 1)

        def _on_mousewheel_linux(event):
            _scroll(-1 if event.num == 4 else 1)

        def _bind_wheel(_event=None):
            canvas.bind_all("<MouseWheel>", _on_mousewheel)
            canvas.bind_all("<Button-4>", _on_mousewheel_linux)
            canvas.bind_all("<Button-5>", _on_mousewheel_linux)

        def _unbind_wheel(_event=None):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")

        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)


def _style_toplevel(win: tk.Misc):
    win.configure(bg=PALETTE["bg"])


def _style_listbox(box: tk.Listbox):
    p = PALETTE
    box.configure(
        background=p["surface_alt"], foreground=p["text"],
        selectbackground=p["accent"], selectforeground="#ffffff",
        highlightthickness=1, highlightbackground=p["border"],
        highlightcolor=p["accent"], relief="flat", borderwidth=0,
        font=FONT_BASE,
    )


def _style_text(box: tk.Text):
    p = PALETTE
    box.configure(
        background=p["surface_alt"], foreground=p["text"],
        insertbackground=p["text"], selectbackground=p["accent"],
        selectforeground="#ffffff", highlightthickness=1,
        highlightbackground=p["border"], highlightcolor=p["accent"],
        relief="flat", borderwidth=0, font=FONT_MONO, padx=8, pady=8,
    )


def serialize_config(cfg: dict) -> str:
    lines = []

    lines.append("[general]")
    lines.append("")
    lines.append("# Change this to your Downloads folder.")
    lines.append(f'downloads = "{cfg["general"]["downloads"]}"')
    lines.append("")
    lines.append("")

    lines.append("[rules]")
    lines.append("")
    for category, extensions in cfg["rules"].items():
        lines.append(f"{category} = [")
        for i, ext in enumerate(extensions):
            comma = "," if i < len(extensions) - 1 else ""
            lines.append(f'    "{ext}"{comma}')
        lines.append("]")
        lines.append("")
    lines.append("")

    lines.append("[subsort]")
    lines.append("# Per-category switch: true = split this category into")
    lines.append("# subfolders by file extension (e.g. Coding/JS/, Coding/PY/).")
    lines.append("# false = files stay directly in the category folder.")
    for category in cfg["rules"].keys():
        enabled = cfg.get("subsort", {}).get(category, False)
        lines.append(f"{category} = {'true' if enabled else 'false'}")
    lines.append("")
    lines.append("")

    behavior = cfg["behavior"]
    lines.append("[behavior]")
    lines.append("")
    lines.append("# Files with unknown extensions go here, sorted into a")
    lines.append("# subfolder per extension (e.g. Other/XYZ/file.xyz).")
    lines.append(f'unknown = "{behavior.get("unknown", "Other")}"')
    lines.append("")
    lines.append("# Options:")
    lines.append("# rename    -> file.pdf, file (1).pdf, file (2).pdf")
    lines.append("# skip      -> leave the new file untouched")
    lines.append("# overwrite -> replace the existing file")
    lines.append(f'duplicate = "{behavior.get("duplicate", "rename")}"')
    lines.append("")
    lines.append("# A file must have the same size for this many checks")
    lines.append("# before it is considered finished.")
    lines.append(f'stability_checks = {int(behavior.get("stability_checks", 3))}')
    lines.append("")
    lines.append("# Seconds between size checks.")
    lines.append(f'stability_delay = {float(behavior.get("stability_delay", 1.0))}')
    lines.append("")
    lines.append("# How many session log files to keep in the logs/ folder. Each")
    lines.append("# run (start to Ctrl+C / exit) writes its own log file; the")
    lines.append("# oldest ones beyond this limit are deleted on startup.")
    lines.append("# 0 = keep every log forever.")
    lines.append(f'max_log_files = {int(behavior.get("max_log_files", 20))}')
    lines.append("")
    lines.append("")

    hotkeys = cfg.get("hotkeys", {})
    lines.append("[hotkeys]")
    lines.append("")
    lines.append("# Global hotkey that undoes the last file move. Works system-wide -")
    lines.append("# the Downloads folder does not need to be open or focused. Needs")
    lines.append('# the "keyboard" package (pip install keyboard). Format examples:')
    lines.append('# "ctrl+alt+z", "ctrl+shift+u", "f9".')
    lines.append(f'undo_move = "{hotkeys.get("undo_move", "ctrl+alt+z")}"')
    lines.append("")
    lines.append("# How many seconds the file restored by Undo stays put before")
    lines.append("# Download Butler automatically sorts it again.")
    lines.append(f'undo_grace_period = {float(hotkeys.get("undo_grace_period", 15))}')
    lines.append("")
    lines.append("# Toggles pause: while paused, new and existing files are left")
    lines.append("# alone, so you can dump a big batch of mixed files into Downloads")
    lines.append("# and sort them all at once by resuming afterwards.")
    lines.append(f'pause_resume = "{hotkeys.get("pause_resume", "ctrl+alt+p")}"')
    lines.append("")
    lines.append("# Shows/hides the small overlay window (bottom-right corner).")
    lines.append(f'toggle_overlay = "{hotkeys.get("toggle_overlay", "ctrl+alt+o")}"')
    lines.append("")
    lines.append("")

    overlay = cfg.get("overlay", {})
    lines.append("[overlay]")
    lines.append("")
    lines.append("# Whether the little Pause/Resume/Undo overlay window shows up")
    lines.append("# when Download Butler starts. You can still show/hide it later")
    lines.append('# with the toggle hotkey above, or the "x" button on the overlay.')
    lines.append(f'enabled = {"true" if overlay.get("enabled", True) else "false"}')
    lines.append("")
    lines.append("# Distance in pixels from the bottom-right corner of the screen.")
    lines.append(f'margin_x = {int(overlay.get("margin_x", 20))}')
    lines.append(f'margin_y = {int(overlay.get("margin_y", 20))}')
    lines.append("")

    return "\n".join(lines)


class ConfigGUI(tk.Tk):

    def __init__(self):
        super().__init__()

        self.title("Download Butler - Konfiguration")
        self.geometry("760x600")
        self.minsize(520, 380)

        _apply_style(self)

        self.rules: dict[str, list[str]] = {}
        self.subsort: dict[str, bool] = {}
        self.selected_category: str | None = None

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=12, pady=(12, 8))

        self.general_tab = ttk.Frame(notebook)
        self.rules_tab = ttk.Frame(notebook)
        self.subsort_tab = ttk.Frame(notebook)
        self.behavior_tab = ttk.Frame(notebook)

        notebook.add(self.general_tab, text="Allgemein")
        notebook.add(self.rules_tab, text="Kategorien")
        notebook.add(self.subsort_tab, text="Unterordner")
        notebook.add(self.behavior_tab, text="Verhalten")

        self._build_general_tab()
        self._build_rules_tab()
        self._build_subsort_tab()
        self._build_behavior_tab()

        notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self.bind_all("<Control-s>", self._on_ctrl_s)
        self.bind_all("<Control-S>", self._on_ctrl_s)

        button_bar = ttk.Frame(self)
        button_bar.pack(fill="x", padx=16, pady=(0, 10))

        ttk.Button(
            button_bar, text="Neu laden", style="Flat.TButton", command=self.reload
        ).pack(side="left")

        ttk.Button(
            button_bar, text="Speichern  (Strg+S)", style="Accent.TButton", command=self.save
        ).pack(side="right")

        status_bar = ttk.Frame(self, style="Card.TFrame")
        status_bar.pack(fill="x")
        self.status_var = tk.StringVar(value="")
        ttk.Label(
            status_bar, textvariable=self.status_var, style="CardMuted.TLabel"
        ).pack(fill="x", padx=16, pady=8)

        if not CONFIG_FILE.exists():
            messagebox.showerror(
                "config.toml nicht gefunden",
                f"Keine Datei gefunden unter:\n{CONFIG_FILE}\n\n"
                "Lege dieses Script in denselben Ordner wie config.toml.",
            )
            self.destroy()
            return

        self.reload()

    # ---------- General tab ----------

    def _build_general_tab(self):
        scroll = ScrollableFrame(self.general_tab)
        scroll.pack(fill="both", expand=True)
        frame = scroll.body

        card = ttk.Labelframe(frame, text="Downloads-Ordner")
        card.pack(fill="x", padx=16, pady=16)

        ttk.Label(
            card,
            text="Dieser Ordner wird von Download Butler überwacht und sortiert.",
            style="CardMuted.TLabel",
        ).pack(anchor="w", padx=14, pady=(12, 8))

        path_row = ttk.Frame(card, style="Card.TFrame")
        path_row.pack(fill="x", padx=14, pady=(0, 14))

        self.downloads_var = tk.StringVar()
        entry = ttk.Entry(path_row, textvariable=self.downloads_var)
        entry.pack(side="left", fill="x", expand=True, ipady=2)

        ttk.Button(path_row, text="Durchsuchen...", command=self._browse_downloads).pack(
            side="left", padx=(8, 0)
        )

    def _numeric_entry(self, parent, var, width, minval=None, maxval=None, is_float=False):
        """A plain text entry restricted to numbers - no spinner arrows."""
        vcmd = (self.register(lambda s: self._validate_numeric(s, is_float)), "%P")
        entry = ttk.Entry(
            parent, textvariable=var, width=width, validate="key", validatecommand=vcmd
        )

        def _clamp(_event=None):
            try:
                value = float(var.get()) if is_float else int(var.get())
            except (ValueError, tk.TclError):
                value = minval if minval is not None else 0
            if minval is not None:
                value = max(minval, value)
            if maxval is not None:
                value = min(maxval, value)
            var.set(value)

        entry.bind("<FocusOut>", _clamp)
        return entry

    @staticmethod
    def _validate_numeric(proposed: str, is_float: bool) -> bool:
        if proposed in ("", "-"):
            return True
        allowed = "0123456789." if is_float else "0123456789"
        if any(ch not in allowed for ch in proposed):
            return False
        if is_float and proposed.count(".") > 1:
            return False
        return True

    def _browse_downloads(self):
        chosen = filedialog.askdirectory(title="Downloads-Ordner wählen")
        if chosen:
            self.downloads_var.set(chosen)

    # ---------- Rules tab ----------

    def _build_rules_tab(self):
        scroll = ScrollableFrame(self.rules_tab)
        scroll.pack(fill="both", expand=True)
        frame = scroll.body

        left = ttk.Labelframe(frame, text="Kategorien")
        left.pack(side="left", fill="y", padx=(16, 8), pady=16)

        list_wrap = ttk.Frame(left, style="Card.TFrame")
        list_wrap.pack(fill="both", expand=True, padx=12, pady=(10, 6))

        self.category_listbox = tk.Listbox(
            list_wrap, exportselection=False, width=20, height=12, activestyle="none"
        )
        _style_listbox(self.category_listbox)
        list_scroll = ttk.Scrollbar(
            list_wrap, orient="vertical", command=self.category_listbox.yview
        )
        self.category_listbox.configure(yscrollcommand=list_scroll.set)
        self.category_listbox.pack(side="left", fill="both", expand=True)
        list_scroll.pack(side="right", fill="y")
        self.category_listbox.bind("<<ListboxSelect>>", self._on_category_select)

        cat_buttons = ttk.Frame(left, style="Card.TFrame")
        cat_buttons.pack(fill="x", padx=12, pady=(0, 12))

        ttk.Button(cat_buttons, text="+", width=3, command=self._add_category).pack(
            side="left"
        )
        ttk.Button(cat_buttons, text="-", width=3, command=self._remove_category).pack(
            side="left", padx=(4, 0)
        )
        ttk.Button(
            cat_buttons, text="Umbenennen", style="Flat.TButton", command=self._rename_category
        ).pack(side="left", padx=(4, 0))

        right = ttk.Labelframe(frame, text="Dateiendungen")
        right.pack(side="left", fill="both", expand=True, padx=(8, 16), pady=16)

        ttk.Label(
            right, text="Eine Endung pro Zeile, mit Punkt, z.B. .pdf", style="CardMuted.TLabel"
        ).pack(anchor="w", padx=14, pady=(10, 6))

        text_wrap = ttk.Frame(right, style="Card.TFrame")
        text_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.extensions_text = tk.Text(text_wrap, height=15, wrap="none")
        _style_text(self.extensions_text)
        text_scroll = ttk.Scrollbar(
            text_wrap, orient="vertical", command=self.extensions_text.yview
        )
        self.extensions_text.configure(yscrollcommand=text_scroll.set)
        self.extensions_text.pack(side="left", fill="both", expand=True)
        text_scroll.pack(side="right", fill="y")

    def _sync_extensions_to_memory(self):
        """Save whatever is currently in the text box into self.rules."""
        if self.selected_category is None:
            return

        raw = self.extensions_text.get("1.0", "end").strip()
        extensions = []

        for line in raw.splitlines():
            ext = line.strip()
            if not ext:
                continue
            if not ext.startswith("."):
                ext = "." + ext
            extensions.append(ext.lower())

        self.rules[self.selected_category] = extensions

    def _on_category_select(self, _event=None):
        self._sync_extensions_to_memory()

        selection = self.category_listbox.curselection()
        if not selection:
            self.selected_category = None
            return

        category = self.category_listbox.get(selection[0])
        self.selected_category = category

        self.extensions_text.delete("1.0", "end")
        self.extensions_text.insert("1.0", "\n".join(self.rules.get(category, [])))

    def _refresh_category_listbox(self, select: str | None = None):
        self.category_listbox.delete(0, "end")
        for category in self.rules.keys():
            self.category_listbox.insert("end", category)

        if select and select in self.rules:
            idx = list(self.rules.keys()).index(select)
            self.category_listbox.selection_set(idx)
            self._on_category_select()

    def _add_category(self):
        self._sync_extensions_to_memory()
        name = self._prompt_text("Neue Kategorie", "Name der Kategorie:")
        if not name:
            return
        if name in self.rules:
            messagebox.showwarning("Existiert bereits", f"'{name}' gibt es schon.")
            return

        self.rules[name] = []
        self._refresh_category_listbox(select=name)

    def _remove_category(self):
        if self.selected_category is None:
            return
        if not messagebox.askyesno(
            "Löschen bestätigen",
            f"Kategorie '{self.selected_category}' wirklich löschen?\n"
            "(Betroffene Dateien landen dann in 'Other'.)",
        ):
            return

        del self.rules[self.selected_category]
        self.subsort.pop(self.selected_category, None)
        self.selected_category = None
        self.extensions_text.delete("1.0", "end")
        self._refresh_category_listbox()

    def _rename_category(self):
        if self.selected_category is None:
            return

        new_name = self._prompt_text(
            "Kategorie umbenennen", "Neuer Name:", initial=self.selected_category
        )
        if not new_name or new_name == self.selected_category:
            return
        if new_name in self.rules:
            messagebox.showwarning("Existiert bereits", f"'{new_name}' gibt es schon.")
            return

        self._sync_extensions_to_memory()
        self.rules[new_name] = self.rules.pop(self.selected_category)
        if self.selected_category in self.subsort:
            self.subsort[new_name] = self.subsort.pop(self.selected_category)

        self.selected_category = new_name
        self._refresh_category_listbox(select=new_name)

    def _prompt_text(self, title: str, label: str, initial: str = "") -> str | None:
        dialog = tk.Toplevel(self)
        _style_toplevel(dialog)
        dialog.title(title)
        dialog.transient(self)
        dialog.grab_set()

        ttk.Label(dialog, text=label).pack(padx=16, pady=(16, 6))
        var = tk.StringVar(value=initial)
        entry = ttk.Entry(dialog, textvariable=var, width=30)
        entry.pack(padx=16, pady=4, ipady=2)
        entry.focus_set()

        result = {"value": None}

        def confirm():
            result["value"] = var.get().strip()
            dialog.destroy()

        def cancel():
            dialog.destroy()

        button_row = ttk.Frame(dialog)
        button_row.pack(pady=(10, 16))
        ttk.Button(button_row, text="OK", style="Accent.TButton", command=confirm).pack(
            side="left", padx=4
        )
        ttk.Button(button_row, text="Abbrechen", style="Flat.TButton", command=cancel).pack(
            side="left", padx=4
        )

        dialog.bind("<Return>", lambda _e: confirm())
        dialog.bind("<Escape>", lambda _e: cancel())

        self.wait_window(dialog)
        return result["value"]

    # ---------- Subsort tab ----------

    def _build_subsort_tab(self):
        scroll = ScrollableFrame(self.subsort_tab)
        scroll.pack(fill="both", expand=True)
        frame = scroll.body

        card = ttk.Labelframe(frame, text="Unterordner pro Kategorie")
        card.pack(fill="both", expand=True, padx=16, pady=16)

        ttk.Label(
            card,
            text="Aktiviert: Dateien dieser Kategorie werden zusätzlich\n"
                 "nach Dateiendung in Unterordner sortiert (z.B. Coding/JS/).",
            style="CardMuted.TLabel",
            justify="left",
        ).pack(anchor="w", padx=14, pady=(12, 10))

        self.subsort_frame = ttk.Frame(card, style="Card.TFrame")
        self.subsort_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.subsort_vars: dict[str, tk.BooleanVar] = {}

    def _refresh_subsort_tab(self):
        self._sync_extensions_to_memory()

        for widget in self.subsort_frame.winfo_children():
            widget.destroy()

        self.subsort_vars = {}

        for category in self.rules.keys():
            var = tk.BooleanVar(value=self.subsort.get(category, False))
            self.subsort_vars[category] = var
            ttk.Checkbutton(
                self.subsort_frame, text=category, variable=var, style="Card.TCheckbutton"
            ).pack(anchor="w", pady=3)

    def _sync_subsort_to_memory(self):
        for category, var in self.subsort_vars.items():
            self.subsort[category] = var.get()

    def _on_tab_changed(self, event):
        clicked = event.widget.tab(event.widget.select(), "text")
        if clicked == "Unterordner":
            self._refresh_subsort_tab()

    # ---------- Behavior tab ----------

    def _build_behavior_tab(self):
        scroll = ScrollableFrame(self.behavior_tab)
        scroll.pack(fill="both", expand=True)

        scroll_frame = ttk.Frame(scroll.body)
        scroll_frame.pack(fill="both", expand=True, padx=16, pady=16)

        # -- Sorting behavior --
        sort_card = ttk.Labelframe(scroll_frame, text="Sortierverhalten")
        sort_card.pack(fill="x", pady=(0, 14))

        grid = ttk.Frame(sort_card, style="Card.TFrame")
        grid.pack(fill="x", padx=14, pady=12)
        grid.columnconfigure(1, weight=1)

        ttk.Label(grid, text='Ordner für unbekannte Endungen ("unknown"):', style="Card.TLabel").grid(
            row=0, column=0, sticky="w", pady=6
        )
        self.unknown_var = tk.StringVar()
        ttk.Entry(grid, textvariable=self.unknown_var, width=20).grid(
            row=0, column=1, sticky="w", pady=6
        )

        ttk.Label(grid, text="Verhalten bei Duplikaten:", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=6
        )
        self.duplicate_var = tk.StringVar()
        ttk.Combobox(
            grid,
            textvariable=self.duplicate_var,
            values=DUPLICATE_MODES,
            state="readonly",
            width=17,
        ).grid(row=1, column=1, sticky="w", pady=6)

        ttk.Label(grid, text="Stabilitäts-Checks (Anzahl):", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=6
        )
        self.stability_checks_var = tk.IntVar()
        self._numeric_entry(
            grid, self.stability_checks_var, width=18, minval=1, maxval=30
        ).grid(row=2, column=1, sticky="w", pady=6)

        ttk.Label(grid, text="Wartezeit zwischen Checks (Sek.):", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", pady=6
        )
        self.stability_delay_var = tk.DoubleVar()
        self._numeric_entry(
            grid, self.stability_delay_var, width=18, minval=0.1, maxval=10.0, is_float=True
        ).grid(row=3, column=1, sticky="w", pady=6)

        ttk.Label(grid, text="Max. Log-Dateien (0 = unbegrenzt):", style="Card.TLabel").grid(
            row=4, column=0, sticky="w", pady=6
        )
        self.max_log_files_var = tk.IntVar()
        self._numeric_entry(
            grid, self.max_log_files_var, width=18, minval=0, maxval=500
        ).grid(row=4, column=1, sticky="w", pady=6)

        # -- Hotkeys & overlay --
        hotkey_card = ttk.Labelframe(scroll_frame, text="Hotkeys & Overlay")
        hotkey_card.pack(fill="x")

        hgrid = ttk.Frame(hotkey_card, style="Card.TFrame")
        hgrid.pack(fill="x", padx=14, pady=12)
        hgrid.columnconfigure(1, weight=1)

        self.overlay_enabled_var = tk.BooleanVar()
        ttk.Checkbutton(
            hgrid,
            text="Mini-Overlay (Pause/Fortsetzen/Undo) beim Start anzeigen",
            variable=self.overlay_enabled_var,
            style="Card.TCheckbutton",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=6)

        ttk.Label(hgrid, text='Hotkey "Letzte Aktion rückgängig":', style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=6
        )
        self.undo_hotkey_var = tk.StringVar()
        self._build_hotkey_picker(hgrid, row=1, column=1, var=self.undo_hotkey_var)

        ttk.Label(hgrid, text="Undo-Sperrzeit vor Neu-Sortierung (Sek.):", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=6
        )
        self.undo_grace_period_var = tk.IntVar()
        self._numeric_entry(
            hgrid, self.undo_grace_period_var, width=18, minval=0, maxval=3600
        ).grid(row=2, column=1, sticky="w", pady=6)

        ttk.Label(hgrid, text="Hotkey Pause/Fortsetzen:", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", pady=6
        )
        self.pause_resume_hotkey_var = tk.StringVar()
        self._build_hotkey_picker(hgrid, row=3, column=1, var=self.pause_resume_hotkey_var)

        ttk.Label(hgrid, text="Hotkey Overlay ein-/ausblenden:", style="Card.TLabel").grid(
            row=4, column=0, sticky="w", pady=6
        )
        self.toggle_overlay_hotkey_var = tk.StringVar()
        self._build_hotkey_picker(hgrid, row=4, column=1, var=self.toggle_overlay_hotkey_var)

    # ---------- Hotkey picker ----------

    # Tk keysyms for modifier keys - held while capturing, never
    # themselves the "main" key of a combo.
    _MODIFIER_KEYSYMS = {
        "Control_L", "Control_R",
        "Alt_L", "Alt_R",
        "Shift_L", "Shift_R",
        "Super_L", "Super_R",
        "Meta_L", "Meta_R",
    }

    # Maps Tk keysyms to the names the "keyboard" package (and our
    # config file) expect. Letters/digits are lowercased separately.
    _KEYSYM_TO_HOTKEY_NAME = {
        "Escape": "esc", "Return": "enter", "Tab": "tab",
        "BackSpace": "backspace", "Delete": "delete", "Insert": "insert",
        "space": "space", "Prior": "page up", "Next": "page down",
        "Home": "home", "End": "end",
        "Left": "left", "Right": "right", "Up": "up", "Down": "down",
        "Caps_Lock": "caps lock",
    }

    def _build_hotkey_picker(self, parent, row, column, var: tk.StringVar):
        row_frame = ttk.Frame(parent, style="Card.TFrame")
        row_frame.grid(row=row, column=column, sticky="w", pady=6)

        entry = ttk.Entry(row_frame, textvariable=var, width=16, state="readonly")
        entry.pack(side="left")

        ttk.Button(
            row_frame,
            text="Hotkey zuweisen",
            style="Outline.TButton",
            command=lambda: self._open_hotkey_capture(var),
        ).pack(side="left", padx=(6, 0))

    def _format_hotkey(self, modifiers: list[str], main_keysym: str) -> str:
        if main_keysym in self._KEYSYM_TO_HOTKEY_NAME:
            main = self._KEYSYM_TO_HOTKEY_NAME[main_keysym]
        elif len(main_keysym) == 1:
            main = main_keysym.lower()
        elif main_keysym.upper().startswith("F") and main_keysym[1:].isdigit():
            main = main_keysym.lower()
        else:
            main = main_keysym.lower()
        return "+".join([*modifiers, main])

    def _open_hotkey_capture(self, target_var: tk.StringVar):
        dialog = tk.Toplevel(self)
        _style_toplevel(dialog)
        dialog.title("Hotkey zuweisen")
        dialog.geometry("380x180")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        held_modifiers: dict[str, str] = {}  # keysym -> display name ("ctrl"/"alt"/"shift")
        captured = {"value": None}

        ttk.Label(
            dialog,
            text="Drücke die gewünschte Tastenkombination...",
            wraplength=340,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(18, 10))

        display_var = tk.StringVar(value="")
        ttk.Label(
            dialog, textvariable=display_var, font=("Segoe UI", 15, "bold")
        ).pack(pady=4)

        hint_var = tk.StringVar(value="")
        ttk.Label(dialog, textvariable=hint_var, style="Muted.TLabel").pack(pady=(0, 10))

        button_bar = ttk.Frame(dialog)
        button_bar.pack(fill="x", padx=18, pady=(0, 14))

        def modifier_name(keysym: str) -> str | None:
            if keysym in ("Control_L", "Control_R"):
                return "ctrl"
            if keysym in ("Alt_L", "Alt_R"):
                return "alt"
            if keysym in ("Shift_L", "Shift_R"):
                return "shift"
            if keysym in ("Super_L", "Super_R", "Meta_L", "Meta_R"):
                return "windows"
            return None

        def on_key_press(event):
            keysym = event.keysym

            if keysym in self._MODIFIER_KEYSYMS:
                name = modifier_name(keysym)
                if name:
                    held_modifiers[keysym] = name
                    display_var.set("+".join(held_modifiers.values()) + "+...")
                return "break"

            mods_order = [m for m in ("ctrl", "alt", "shift", "windows") if m in held_modifiers.values()]
            hotkey = self._format_hotkey(mods_order, keysym)
            captured["value"] = hotkey
            display_var.set(hotkey)
            hint_var.set("Bestätigen zum Übernehmen, oder erneut drücken.")
            confirm_btn.state(["!disabled"])
            return "break"

        def on_key_release(event):
            held_modifiers.pop(event.keysym, None)
            if captured["value"] is None:
                if held_modifiers:
                    display_var.set("+".join(held_modifiers.values()) + "+...")
                else:
                    display_var.set("")
            return "break"

        def confirm():
            if captured["value"]:
                target_var.set(captured["value"])
            dialog.destroy()

        def cancel():
            dialog.destroy()

        confirm_btn = ttk.Button(button_bar, text="Bestätigen", style="Accent.TButton", command=confirm)
        confirm_btn.pack(side="right")
        confirm_btn.state(["disabled"])
        ttk.Button(button_bar, text="Abbrechen", style="Flat.TButton", command=cancel).pack(
            side="right", padx=(0, 6)
        )

        dialog.bind("<KeyPress>", on_key_press)
        dialog.bind("<KeyRelease>", on_key_release)
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.focus_force()

    # ---------- Load / Save ----------

    def _on_ctrl_s(self, event=None):
        self.save()
        return "break"

    def reload(self):
        try:
            cfg = load_config()
        except Exception as e:
            messagebox.showerror("Fehler beim Laden", str(e))
            return

        self.downloads_var.set(cfg["general"].get("downloads", ""))

        self.rules = {
            category: list(extensions)
            for category, extensions in cfg["rules"].items()
        }
        self.subsort = dict(cfg.get("subsort", {}))

        behavior = cfg.get("behavior", {})
        self.unknown_var.set(behavior.get("unknown", "Other"))
        self.duplicate_var.set(behavior.get("duplicate", "rename"))
        self.stability_checks_var.set(int(behavior.get("stability_checks", 3)))
        self.stability_delay_var.set(float(behavior.get("stability_delay", 1.0)))
        self.max_log_files_var.set(int(behavior.get("max_log_files", 20)))

        hotkeys = cfg.get("hotkeys", {})
        self.undo_hotkey_var.set(hotkeys.get("undo_move", "ctrl+alt+z"))
        self.undo_grace_period_var.set(int(hotkeys.get("undo_grace_period", 15)))
        self.pause_resume_hotkey_var.set(hotkeys.get("pause_resume", "ctrl+alt+p"))
        self.toggle_overlay_hotkey_var.set(hotkeys.get("toggle_overlay", "ctrl+alt+o"))

        overlay_cfg = cfg.get("overlay", {})
        self.overlay_enabled_var.set(bool(overlay_cfg.get("enabled", True)))
        # Not exposed in the UI, but preserved across saves.
        self._overlay_margin_x = int(overlay_cfg.get("margin_x", 20))
        self._overlay_margin_y = int(overlay_cfg.get("margin_y", 20))

        self.selected_category = None
        self.extensions_text.delete("1.0", "end")
        self._refresh_category_listbox()

        self.status_var.set(f"Geladen von {CONFIG_FILE}")

    def save(self):
        self._sync_extensions_to_memory()
        self._sync_subsort_to_memory()

        downloads_path = self.downloads_var.get().strip()
        if not downloads_path:
            messagebox.showwarning("Fehlt", "Bitte einen Downloads-Ordner angeben.")
            return

        for category, extensions in self.rules.items():
            if not extensions:
                if not messagebox.askyesno(
                    "Leere Kategorie",
                    f"'{category}' hat keine Dateiendungen. Trotzdem speichern?",
                ):
                    return

        undo_hotkey = self.undo_hotkey_var.get().strip() or "ctrl+alt+z"
        pause_resume_hotkey = self.pause_resume_hotkey_var.get().strip() or "ctrl+alt+p"
        toggle_overlay_hotkey = self.toggle_overlay_hotkey_var.get().strip() or "ctrl+alt+o"

        cfg = {
            "general": {"downloads": downloads_path.replace("\\", "/")},
            "rules": self.rules,
            "subsort": self.subsort,
            "behavior": {
                "unknown": self.unknown_var.get().strip() or "Other",
                "duplicate": self.duplicate_var.get() or "rename",
                "stability_checks": self.stability_checks_var.get(),
                "stability_delay": self.stability_delay_var.get(),
                "max_log_files": self.max_log_files_var.get(),
            },
            "hotkeys": {
                "undo_move": undo_hotkey,
                "undo_grace_period": self.undo_grace_period_var.get(),
                "pause_resume": pause_resume_hotkey,
                "toggle_overlay": toggle_overlay_hotkey,
            },
            "overlay": {
                "enabled": self.overlay_enabled_var.get(),
                "margin_x": getattr(self, "_overlay_margin_x", 20),
                "margin_y": getattr(self, "_overlay_margin_y", 20),
            },
        }

        try:
            CONFIG_FILE.write_text(serialize_config(cfg), encoding="utf-8")
        except Exception as e:
            messagebox.showerror("Fehler beim Speichern", str(e))
            return

        # Signal a running Download Butler instance to reload its
        # config.toml. It polls for this file once a second, so
        # changes apply within ~1s - no restart needed (except when
        # the Downloads folder itself changed, which still needs the
        # watcher to be re-pointed, handled on the Butler side).
        try:
            RELOAD_FLAG.touch()
        except OSError:
            pass

        self.status_var.set("Gespeichert.")
        messagebox.showinfo(
            "Gespeichert",
            "config.toml wurde aktualisiert.\n"
            "Ein laufender Download Butler übernimmt die Änderungen\n"
            "automatisch innerhalb weniger Sekunden.",
        )
