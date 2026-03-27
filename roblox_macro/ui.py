import sys
import tkinter as tk
from tkinter import scrolledtext, messagebox, filedialog, ttk

from pynput import keyboard

from . import config
from .bot import run_calibration, start_bot_thread, stop_bot_thread


class TextRedirector(object):
    def __init__(self, widget, tag="stdout"):
        self.widget = widget
        self.tag = tag

    def write(self, str):
        self.widget.configure(state="normal")
        self.widget.insert(tk.END, str)
        self.widget.see(tk.END)
        self.widget.configure(state="disabled")

    def flush(self):
        pass


def open_settings(parent, entries_ref, vars_ref, on_save_callback):
    dialog = tk.Toplevel(parent)
    dialog.title("Settings")
    dialog.geometry("480x360")
    dialog.resizable(False, False)
    dialog.grab_set()

    bg_color = "#1e1e1e"
    fg_color = "#e0e0e0"
    entry_bg = "#3c3c3c"
    button_bg = "#404040"
    dialog.configure(bg=bg_color)

    style = ttk.Style(dialog)
    style.theme_use("default")
    style.configure("Dark.TNotebook", background=bg_color, borderwidth=0)
    style.configure(
        "Dark.TNotebook.Tab",
        background=button_bg,
        foreground=fg_color,
        padding=[10, 4],
        borderwidth=0,
    )
    style.map(
        "Dark.TNotebook.Tab",
        background=[("selected", "#2a2a2a")],
        foreground=[("selected", "#4fc3f7")],
    )
    style.configure("Dark.TFrame", background=bg_color)

    notebook = ttk.Notebook(dialog, style="Dark.TNotebook")
    notebook.pack(fill="both", expand=True, padx=8, pady=(8, 0))

    def make_tab(label):
        f = ttk.Frame(notebook, style="Dark.TFrame")
        notebook.add(f, text=label)
        return f

    def add_field(parent_frame, row, label, key, default, show=""):
        tk.Label(
            parent_frame,
            text=label,
            bg=bg_color,
            fg=fg_color,
            font=("Segoe UI", 9),
        ).grid(row=row, column=0, sticky="w", padx=(10, 6), pady=5)
        e = tk.Entry(
            parent_frame,
            width=36,
            bg=entry_bg,
            fg="#ffffff",
            insertbackground="white",
            show=show,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#555",
            highlightcolor="#4fc3f7",
        )
        e.insert(0, default)
        e.grid(row=row, column=1, padx=(0, 10), pady=5, sticky="w")
        entries_ref[key] = e

    tab_general = make_tab("General")
    tab_general.columnconfigure(1, weight=1)

    tk.Label(
        tab_general,
        text="Tesseract path:",
        bg=bg_color,
        fg=fg_color,
        font=("Segoe UI", 9),
    ).grid(row=0, column=0, sticky="w", padx=(10, 6), pady=5)
    tess_frame = tk.Frame(tab_general, bg=bg_color)
    tess_frame.grid(row=0, column=1, sticky="w", padx=(0, 10), pady=5)
    tess_e = tk.Entry(
        tess_frame,
        width=28,
        bg=entry_bg,
        fg="#ffffff",
        insertbackground="white",
        relief="flat",
        highlightthickness=1,
        highlightbackground="#555",
        highlightcolor="#4fc3f7",
    )
    tess_e.insert(0, config.TESSERACT_PATH)
    tess_e.pack(side="left")
    entries_ref["TESSERACT_PATH"] = tess_e

    def browse():
        p = filedialog.askopenfilename(filetypes=[("Exe", "*.exe")])
        if p:
            tess_e.delete(0, tk.END)
            tess_e.insert(0, p)

    tk.Button(
        tess_frame,
        text="Browse",
        command=browse,
        bg=button_bg,
        fg="#ffffff",
        relief="flat",
        padx=6,
    ).pack(side="left", padx=(4, 0))

    add_field(tab_general, 1, "Hotbar key:", "HOTBAR_KEY", config.HOTBAR_KEY)
    add_field(
        tab_general,
        2,
        "Batch wait (min):",
        "BATCH_WAIT_MINUTES",
        str(config.BATCH_WAIT_MINUTES),
    )
    add_field(
        tab_general, 3, "Settle time (s):", "SETTLE_TIME", str(config.SETTLE_TIME)
    )

    tab_bot = make_tab("Bot")
    tab_bot.columnconfigure(1, weight=1)

    auto_trade_var = tk.BooleanVar(value=config.AUTO_TRADE_ENABLED)
    afk_jump_var = tk.BooleanVar(value=config.AFK_JUMP_ENABLED)
    vars_ref["AUTO_TRADE_ENABLED"] = auto_trade_var
    vars_ref["AFK_JUMP_ENABLED"] = afk_jump_var

    tk.Checkbutton(
        tab_bot,
        text="Enable auto trade",
        variable=auto_trade_var,
        bg=bg_color,
        fg=fg_color,
        selectcolor=entry_bg,
        activebackground=bg_color,
        activeforeground=fg_color,
    ).grid(row=0, column=0, sticky="w", padx=10, pady=8)
    tk.Checkbutton(
        tab_bot,
        text="Enable AFK jumps",
        variable=afk_jump_var,
        bg=bg_color,
        fg=fg_color,
        selectcolor=entry_bg,
        activebackground=bg_color,
        activeforeground=fg_color,
    ).grid(row=1, column=0, sticky="w", padx=10, pady=4)

    tab_secrets = make_tab("Secrets")
    tab_secrets.columnconfigure(1, weight=1)

    tk.Label(
        tab_secrets,
        text="Tokens are masked. Click the field to reveal.",
        bg=bg_color,
        fg="#888",
        font=("Segoe UI", 8),
    ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 2))

    add_field(
        tab_secrets,
        1,
        "Bot token:",
        "TELEGRAM_BOT_TOKEN",
        config.TELEGRAM_BOT_TOKEN,
        show="•",
    )
    add_field(
        tab_secrets,
        2,
        "Chat ID:",
        "TELEGRAM_CHAT_ID",
        config.TELEGRAM_CHAT_ID,
        show="•",
    )

    def make_toggle(key, row):
        shown = tk.BooleanVar(value=False)

        def toggle():
            e = entries_ref[key]
            e.config(show="" if shown.get() else "•")

        tk.Checkbutton(
            tab_secrets,
            text="Show",
            variable=shown,
            command=toggle,
            bg=bg_color,
            fg="#888",
            selectcolor=entry_bg,
            font=("Segoe UI", 8),
            activebackground=bg_color,
        ).grid(row=row, column=2, padx=4)

    make_toggle("TELEGRAM_BOT_TOKEN", 1)
    make_toggle("TELEGRAM_CHAT_ID", 2)

    btn_bar = tk.Frame(dialog, bg="#2a2a2a")
    btn_bar.pack(fill="x", side="bottom", padx=0, pady=0)

    def on_save():
        data = {k: v.get() for k, v in entries_ref.items()}
        data.update({k: v.get() for k, v in vars_ref.items()})
        config.save_config(data)
        on_save_callback(data)
        dialog.destroy()
        messagebox.showinfo("Saved", "Config updated!")

    tk.Button(
        btn_bar,
        text="Cancel",
        command=dialog.destroy,
        bg=button_bg,
        fg=fg_color,
        relief="flat",
        padx=10,
        pady=6,
    ).pack(side="right", padx=(4, 8), pady=8)
    tk.Button(
        btn_bar,
        text="Save",
        command=on_save,
        bg="#2e7d32",
        fg="white",
        relief="flat",
        padx=10,
        pady=6,
    ).pack(side="right", pady=8)


def start_global_hotkeys(on_start_callback, on_stop_callback, on_batch_callback):
    def on_press(key):
        try:
            if key == keyboard.Key.f5:
                on_start_callback()
            elif key == keyboard.Key.f6:
                on_stop_callback()
            elif key == keyboard.Key.f10:
                on_batch_callback()
        except Exception:
            pass

    listener = keyboard.Listener(on_press=on_press)
    listener.start()


def create_gui():
    config.load_config()
    root = tk.Tk()
    root.title("Owen is the Goat 67676767")
    root.geometry("520x420")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    BG = "#1a1a1a"
    SURFACE = "#111111"
    BORDER = "#2a2a2a"
    FG = "#cccccc"
    BTN_DEF = "#333333"
    BTN_BDR = "#444444"
    MONO = ("Consolas", 10)

    root.configure(bg=BG)

    def surface_frame(parent, **kw):
        return tk.Frame(
            parent,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            **kw,
        )

    def label(parent, text, fg=FG, size=10, **kw):
        return tk.Label(
            parent,
            text=text,
            bg=parent["bg"],
            fg=fg,
            font=("Segoe UI", size),
            **kw,
        )

    titlebar = tk.Frame(root, bg="#111111", highlightbackground=BORDER, highlightthickness=1)
    titlebar.pack(fill="x")

    status_dot = tk.Label(titlebar, text="●", bg="#111111", fg="#555555", font=("Segoe UI", 9))
    status_dot.pack(side="left", padx=(12, 4), pady=8)

    gear_btn = tk.Button(
        titlebar,
        text="⚙",
        bg="#111111",
        fg="#777777",
        activebackground="#222222",
        activeforeground="#aaaaaa",
        relief="flat",
        font=("Segoe UI", 13),
        cursor="hand2",
        bd=0,
        command=lambda: open_settings(root, _entries, _vars, apply_config),
    )
    gear_btn.pack(side="right", padx=10, pady=6)

    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=12, pady=10)

    stat_row = tk.Frame(body, bg=BG)
    stat_row.pack(fill="x", pady=(0, 8))
    stat_row.columnconfigure((0, 1, 2), weight=1)

    stat_labels = {}
    for col, (key, title, default) in enumerate([
        ("status", "Status", "Idle"),
        ("next_batch", "Next batch", "—"),
        ("last_action", "Last action", "—"),
    ]):
        card = surface_frame(stat_row)
        card.grid(row=0, column=col, padx=(0 if col == 0 else 5, 0), sticky="ew")
        label(card, title.upper(), fg="#555555", size=8).pack(anchor="w", padx=10, pady=(8, 0))
        v = tk.StringVar(value=default)
        stat_labels[key] = v
        tk.Label(
            card,
            textvariable=v,
            bg=SURFACE,
            fg=FG,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=10, pady=(2, 8))

    def set_stat(key, val, color=FG):
        stat_labels[key].set(val)

    def on_bot_ui_update(key, value):
        # Bot runs on a background thread; marshal UI updates to Tk main thread.
        root.after(0, lambda: set_stat(key, value))

    def set_status(running: bool):
        if running:
            status_dot.configure(fg="#4caf50")
            set_stat("status", "Running", "#4caf50")
        else:
            status_dot.configure(fg="#555555")
            set_stat("status", "Idle")

    toggle_card = surface_frame(body)
    toggle_card.pack(fill="x", pady=(0, 8))

    auto_trade_var = tk.BooleanVar(value=config.AUTO_TRADE_ENABLED)
    afk_jump_var = tk.BooleanVar(value=config.AFK_JUMP_ENABLED)
    _vars = {"AUTO_TRADE_ENABLED": auto_trade_var, "AFK_JUMP_ENABLED": afk_jump_var}

    def toggle_row(parent, text, var, col):
        f = tk.Frame(parent, bg=SURFACE)
        f.pack(side="left", padx=16, pady=10)
        tk.Checkbutton(
            f,
            text=text,
            variable=var,
            bg=SURFACE,
            fg=FG,
            selectcolor="#2e7d32",
            activebackground=SURFACE,
            activeforeground=FG,
            font=("Segoe UI", 10),
            cursor="hand2",
            relief="flat",
            bd=0,
        ).pack()

    toggle_row(toggle_card, "Auto trade", auto_trade_var, 0)
    toggle_row(toggle_card, "AFK jumps", afk_jump_var, 1)

    btn_row = tk.Frame(body, bg=BG)
    btn_row.pack(fill="x", pady=(0, 8))
    btn_row.columnconfigure((0, 1, 2, 3), weight=1)

    def on_start():
        _save_toggles()
        set_stat("next_batch", "Starting...")
        set_stat("last_action", "Launching bot")
        start_bot_thread(on_bot_ui_update)
        set_status(True)

    def on_stop():
        stop_bot_thread()
        set_stat("next_batch", "—")
        set_stat("last_action", "Stopping...")
        set_status(False)

    def on_start_batch_now():
        if config.bot_thread and config.bot_thread.is_alive():
            config.START_BATCH_NOW = True
            print("[*] MANUAL OVERRIDE: Starting batch now.")
        else:
            messagebox.showwarning("Bot Not Running", "Please start the bot first (F5).")

    def _save_toggles():
        config.AUTO_TRADE_ENABLED = auto_trade_var.get()
        config.AFK_JUMP_ENABLED = afk_jump_var.get()

    for col, (txt, cmd, bgg, fgg) in enumerate([
        ("Start  F5", on_start, "#2e7d32", "#ffffff"),
        ("Stop  F6", on_stop, BTN_DEF, FG),
        ("Calibrate", run_calibration, BTN_DEF, FG),
        ("Batch  F10", on_start_batch_now, "#1a3a5c", "#7ab8f5"),
    ]):
        b = tk.Button(
            btn_row,
            text=txt,
            command=cmd,
            bg=bgg,
            fg=fgg,
            activebackground=bgg,
            activeforeground=fgg,
            relief="flat",
            font=("Segoe UI", 10),
            cursor="hand2",
            bd=0,
            highlightbackground=BTN_BDR,
            highlightthickness=1,
        )
        b.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 5, 0), pady=(0, 8))

    log_card = surface_frame(body)
    log_card.pack(fill="both", expand=True)

    label(log_card, "LOG", fg="#555555", size=8).pack(anchor="w", padx=10, pady=(6, 0))

    log_text = scrolledtext.ScrolledText(
        log_card,
        state="disabled",
        height=10,
        bg=SURFACE,
        fg="#aaaaaa",
        insertbackground="white",
        font=MONO,
        relief="flat",
        borderwidth=0,
        selectbackground="#333",
    )
    log_text.pack(fill="both", expand=True, padx=8, pady=(2, 8))

    sys.stdout = TextRedirector(log_text)

    _entries = {}

    def apply_config(data):
        config.TESSERACT_PATH = data.get("TESSERACT_PATH", config.TESSERACT_PATH)
        config.HOTBAR_KEY = data.get("HOTBAR_KEY", config.HOTBAR_KEY)
        config.BATCH_WAIT_MINUTES = float(
            data.get("BATCH_WAIT_MINUTES", config.BATCH_WAIT_MINUTES)
        )
        config.SETTLE_TIME = float(data.get("SETTLE_TIME", config.SETTLE_TIME))
        config.TELEGRAM_BOT_TOKEN = data.get(
            "TELEGRAM_BOT_TOKEN", config.TELEGRAM_BOT_TOKEN
        )
        config.TELEGRAM_CHAT_ID = data.get("TELEGRAM_CHAT_ID", config.TELEGRAM_CHAT_ID)
        config.AUTO_TRADE_ENABLED = data.get(
            "AUTO_TRADE_ENABLED", config.AUTO_TRADE_ENABLED
        )
        config.AFK_JUMP_ENABLED = data.get("AFK_JUMP_ENABLED", config.AFK_JUMP_ENABLED)
        auto_trade_var.set(config.AUTO_TRADE_ENABLED)
        afk_jump_var.set(config.AFK_JUMP_ENABLED)

    root.bind("<F5>", lambda e: on_start())
    root.bind("<F6>", lambda e: on_stop())
    root.bind("<F10>", lambda e: on_start_batch_now())
    start_global_hotkeys(on_start, on_stop, on_start_batch_now)
    root.mainloop()
