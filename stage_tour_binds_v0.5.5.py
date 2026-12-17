import ctypes
import ctypes.wintypes
import json
import logging
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

__version__ = "0.5.5"


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = get_app_dir()
CONFIG_PATH = BASE_DIR / "binds.json"
LOG_PATH = BASE_DIR / "crash.log"

DEFAULT_GAME_TARGET = {
    "exe_path": "",
    "exe_name": "",
    "window_title": "Stage Tour",
}

DEFAULT_BINDS = {
    "Green": {"src": "z", "dst": "1", "color": "#22c55e"},
    "Red": {"src": "x", "dst": "2", "color": "#ef4444"},
    "Yellow": {"src": "c", "dst": "3", "color": "#eab308"},
    "Blue": {"src": "v", "dst": "4", "color": "#3b82f6"},
    "Orange": {"src": "b", "dst": "5", "color": "#f97316"},
    "Strum": {"src": "enter", "dst": "return", "color": "#f59e0b"},
    "Star Power": {"src": "space", "dst": "backspace", "color": "#06b6d4"},
}

BG = "#0f1117"
CARD = "#171a24"
CARD_HOVER = "#1f2433"
TEXT = "#f1f5f9"
MUTED = "#94a3b8"
ACCENT = "#8b5cf6"
ACCENT_ACTIVE = "#7c3aed"
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#ef4444"


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    if os.name != "nt" or is_admin():
        return False
    try:
        if getattr(sys, "frozen", False):
            target = sys.executable
            params = " ".join(f'"{arg}"' for arg in sys.argv[1:])
        else:
            target = sys.executable
            script_path = str(Path(__file__).resolve())
            extra_args = " ".join(f'"{arg}"' for arg in sys.argv[1:])
            params = f'"{script_path}" {extra_args}'.strip()

        ret = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            target,
            params or None,
            str(BASE_DIR),
            1,
        )
        return ret > 32
    except Exception:
        return False


def setup_crash_logger() -> logging.Logger:
    logger = logging.getLogger("stage_tour_remapper")
    logger.setLevel(logging.ERROR)
    logger.handlers.clear()

    file_handler = logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8")

    class VersionFilter(logging.Filter):
        def filter(self, record):
            record.version = __version__
            return True

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] v%(version)s: %(message)s"
    )
    file_handler.addFilter(VersionFilter())
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


crash_logger = setup_crash_logger()


def handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    crash_logger.error(
        "Unhandled crash occurred:",
        exc_info=(exc_type, exc_value, exc_traceback),
    )
    try:
        messagebox.showerror(
            f"Crash — v{__version__}",
            f"An unexpected error occurred.\nDetails were saved to:\n{LOG_PATH}",
        )
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc_value, exc_traceback)


def handle_thread_exception(args):
    handle_uncaught_exception(args.exc_type, args.exc_value, args.exc_traceback)


sys.excepthook = handle_uncaught_exception
threading.excepthook = handle_thread_exception


# --- Win32 window & process helpers ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

VK_CODES = {
    "backspace": 0x08,
    "tab": 0x09,
    "return": 0x0D,
    "enter": 0x0D,
    "shift_l": 0xA0,
    "shift_r": 0xA1,
    "control_l": 0xA2,
    "control_r": 0xA3,
    "alt_l": 0xA4,
    "alt_r": 0xA5,
    "space": 0x20,
    "prior": 0x21,
    "page_up": 0x21,
    "next": 0x22,
    "page_down": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
}
for ch in "0123456789abcdefghijklmnopqrstuvwxyz":
    VK_CODES[ch] = ord(ch.upper())

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0xA1, 0xA3, 0xA5}


def send_win32_key(key_name: str, key_up: bool = False):
    k = (key_name or "").strip().lower()
    vk = VK_CODES.get(k)
    if vk is None and len(k) == 1:
        vk = ord(k.upper())
    if vk is None:
        return False

    scan = user32.MapVirtualKeyW(vk, 0)
    flags = KEYEVENTF_KEYUP if key_up else 0
    if vk in EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    user32.keybd_event(vk, scan, flags, 0)
    return True


def get_window_title(hwnd) -> str:
    if not hwnd:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def get_window_exe_name(hwnd) -> str:
    if not hwnd:
        return ""
    pid = ctypes.wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h_proc:
        return ""
    try:
        size = ctypes.wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(1024)
        if kernel32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
    finally:
        kernel32.CloseHandle(h_proc)
    return ""


def matches_target(hwnd, target: dict) -> bool:
    title = get_window_title(hwnd)
    if not title:
        return False
    exe_name = (target.get("exe_name") or "").strip().lower()
    win_filter = (target.get("window_title") or "").strip().lower()

    if exe_name:
        return get_window_exe_name(hwnd) == exe_name
    if win_filter:
        return win_filter in title.lower()
    return False


def find_target_window_title(target: dict) -> str | None:
    found = []

    def callback(hwnd, lparam):
        if user32.IsWindowVisible(hwnd) and matches_target(hwnd, target):
            found.append(get_window_title(hwnd))
            return False
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return found[0] if found else None


def is_target_focused(target: dict) -> bool:
    try:
        hwnd = user32.GetForegroundWindow()
        return matches_target(hwnd, target)
    except Exception:
        return False


def normalize_binds(raw_binds: dict) -> dict:
    normalized = {}
    for lane, info in raw_binds.items():
        if not isinstance(info, dict):
            continue
        lane_name = "Star Power" if lane.lower() == "overdrive" else lane
        entry = dict(info)
        if lane_name == "Star Power":
            if entry.get("color") == "#a855f7":
                entry["color"] = "#06b6d4"
            if not entry.get("dst"):
                entry["dst"] = "backspace"
        normalized[lane_name] = entry

    if "Strum" not in normalized:
        normalized["Strum"] = dict(DEFAULT_BINDS["Strum"])
    if "Star Power" not in normalized:
        normalized["Star Power"] = dict(DEFAULT_BINDS["Star Power"])

    ordered = {}
    for key in ["Green", "Red", "Yellow", "Blue", "Orange", "Strum", "Star Power"]:
        if key in normalized:
            ordered[key] = normalized[key]
    for key, val in normalized.items():
        if key not in ordered:
            ordered[key] = val
    return ordered


def load_config() -> tuple[dict, dict]:
    if not CONFIG_PATH.exists():
        cfg = {
            "target": dict(DEFAULT_GAME_TARGET),
            "binds": json.loads(json.dumps(DEFAULT_BINDS)),
        }
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return cfg["target"], cfg["binds"]

    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if "binds" in data and "target" in data:
        target = {**DEFAULT_GAME_TARGET, **data["target"]}
        binds = normalize_binds(data["binds"])
        return target, binds

    target = dict(DEFAULT_GAME_TARGET)
    binds = normalize_binds(data) if data else json.loads(json.dumps(DEFAULT_BINDS))
    save_config(target, binds)
    return target, binds


def save_config(target: dict, binds: dict):
    CONFIG_PATH.write_text(
        json.dumps({"target": target, "binds": binds}, indent=2),
        encoding="utf-8",
    )


class StageTourApp:
    def __init__(self, root: tk.Tk):
        import keyboard

        self.keyboard = keyboard
        self.root = root
        self.target, self.binds = load_config()

        self.root.title(f"Stage Tour Keybind Studio v{__version__}")
        self.root.geometry("540x730")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        self.connected = False
        self.hooks = []
        self.held = set()
        self.capturing = None
        self.src_buttons = {}
        self.dst_buttons = {}

        self._build_ui()
        self._refresh_target_label()
        self._poll_status()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _emit_press(self, dst: str):
        if not send_win32_key(dst, key_up=False):
            self.keyboard.press(dst)

    def _emit_release(self, dst: str):
        if not send_win32_key(dst, key_up=True):
            self.keyboard.release(dst)

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg=BG, padx=24, pady=14)
        header.pack(fill="x")

        title_row = tk.Frame(header, bg=BG)
        title_row.pack(fill="x")

        tk.Label(
            title_row,
            text="STAGE TOUR",
            font=("Segoe UI", 20, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(side="left")

        tk.Label(
            title_row,
            text=f"  KEYBIND STUDIO  v{__version__}",
            font=("Segoe UI", 10, "bold"),
            fg=ACCENT,
            bg=BG,
        ).pack(side="left", pady=(6, 0))

        tk.Label(
            header,
            text="External remapper • Zero game file edits • Linked game window only",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=BG,
        ).pack(anchor="w", pady=(2, 0))

        # Status & Connect Card
        status_card = tk.Frame(
            self.root, bg=CARD, padx=18, pady=11,
            highlightthickness=1, highlightbackground="#262b3b"
        )
        status_card.pack(fill="x", padx=24, pady=(0, 8))

        left_status = tk.Frame(status_card, bg=CARD)
        left_status.pack(side="left", fill="x", expand=True)

        dot_row = tk.Frame(left_status, bg=CARD)
        dot_row.pack(anchor="w")

        self.status_dot = tk.Canvas(dot_row, width=12, height=12, bg=CARD, highlightthickness=0)
        self.dot_id = self.status_dot.create_oval(2, 2, 10, 10, fill=AMBER, outline="")
        self.status_dot.pack(side="left", padx=(0, 8))

        self.status_title = tk.Label(
            dot_row,
            text="Disconnected",
            font=("Segoe UI", 11, "bold"),
            fg=TEXT,
            bg=CARD,
        )
        self.status_title.pack(side="left")

        self.status_sub = tk.Label(
            left_status,
            text="Click Connect to hook linked target",
            font=("Segoe UI", 8),
            fg=MUTED,
            bg=CARD,
        )
        self.status_sub.pack(anchor="w", pady=(2, 0))

        action_btns = tk.Frame(status_card, bg=CARD)
        action_btns.pack(side="right")

        self.launch_btn = tk.Button(
            action_btns,
            text="Launch Game",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT,
            bg="#242938",
            activebackground=CARD_HOVER,
            activeforeground=TEXT,
            relief="flat",
            padx=12,
            pady=8,
            cursor="hand2",
            command=self.launch_game,
        )
        self.launch_btn.pack(side="left", padx=(0, 8))

        self.connect_btn = tk.Button(
            action_btns,
            text="Connect Game",
            font=("Segoe UI", 9, "bold"),
            fg="#ffffff",
            bg=ACCENT,
            activebackground=ACCENT_ACTIVE,
            activeforeground="#ffffff",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.toggle_connect,
        )
        self.connect_btn.pack(side="left")

        # Linked Game Card
        link_card = tk.Frame(
            self.root, bg=CARD, padx=18, pady=9,
            highlightthickness=1, highlightbackground="#262b3b"
        )
        link_card.pack(fill="x", padx=24, pady=(0, 10))

        link_left = tk.Frame(link_card, bg=CARD)
        link_left.pack(side="left", fill="x", expand=True)

        tk.Label(
            link_left,
            text="LINKED TARGET",
            font=("Segoe UI", 8, "bold"),
            fg=MUTED,
            bg=CARD,
        ).pack(anchor="w")

        self.target_label = tk.Label(
            link_left,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT,
            bg=CARD,
        )
        self.target_label.pack(anchor="w", pady=(1, 0))

        link_btns = tk.Frame(link_card, bg=CARD)
        link_btns.pack(side="right")

        tk.Button(
            link_btns,
            text="Browse .EXE",
            font=("Segoe UI", 8, "bold"),
            fg=TEXT,
            bg="#242938",
            activebackground=CARD_HOVER,
            activeforeground=TEXT,
            relief="flat",
            padx=10,
            pady=6,
            cursor="hand2",
            command=self.browse_exe,
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            link_btns,
            text="Pick Window",
            font=("Segoe UI", 8, "bold"),
            fg=TEXT,
            bg="#242938",
            activebackground=CARD_HOVER,
            activeforeground=TEXT,
            relief="flat",
            padx=10,
            pady=6,
            cursor="hand2",
            command=self.pick_active_window,
        ).pack(side="left")

        # Keybinds Header
        section_bar = tk.Frame(self.root, bg=BG, padx=24)
        section_bar.pack(fill="x", pady=(2, 4))

        tk.Label(
            section_bar,
            text="ACTION / LANE",
            font=("Segoe UI", 8, "bold"),
            fg=MUTED,
            bg=BG,
        ).pack(side="left")

        tk.Label(
            section_bar,
            text="GAME KEY (CLICK)",
            font=("Segoe UI", 8, "bold"),
            fg=MUTED,
            bg=BG,
        ).pack(side="right", padx=(0, 4))

        tk.Label(
            section_bar,
            text="YOUR KEY (CLICK)",
            font=("Segoe UI", 8, "bold"),
            fg=MUTED,
            bg=BG,
        ).pack(side="right", padx=(0, 42))

        # Keybind Rows
        list_frame = tk.Frame(self.root, bg=BG, padx=24)
        list_frame.pack(fill="both", expand=True)

        for lane, info in self.binds.items():
            row = tk.Frame(
                list_frame, bg=CARD, padx=14, pady=8,
                highlightthickness=1, highlightbackground="#232838"
            )
            row.pack(fill="x", pady=3)

            color_bar = tk.Frame(row, bg=info["color"], width=6, height=24)
            color_bar.pack(side="left", padx=(0, 12))

            tk.Label(
                row,
                text=lane,
                font=("Segoe UI", 11, "bold"),
                fg=TEXT,
                bg=CARD,
                width=11,
                anchor="w",
            ).pack(side="left")

            dst_btn = tk.Button(
                row,
                text=info["dst"].upper(),
                font=("Consolas", 10, "bold"),
                fg=MUTED,
                bg="#10131b",
                activebackground=ACCENT,
                activeforeground="#ffffff",
                relief="flat",
                width=10,
                pady=3,
                cursor="hand2",
                command=lambda l=lane: self.start_rebind(l, "dst"),
            )
            dst_btn.pack(side="right")
            self.dst_buttons[lane] = dst_btn

            tk.Label(
                row,
                text="→",
                font=("Segoe UI", 11, "bold"),
                fg=MUTED,
                bg=CARD,
            ).pack(side="right", padx=12)

            src_btn = tk.Button(
                row,
                text=info["src"].upper(),
                font=("Consolas", 10, "bold"),
                fg=TEXT,
                bg="#242938",
                activebackground=ACCENT,
                activeforeground="#ffffff",
                relief="flat",
                width=10,
                pady=3,
                cursor="hand2",
                command=lambda l=lane: self.start_rebind(l, "src"),
            )
            src_btn.pack(side="right")
            self.src_buttons[lane] = src_btn

        # Footer
        footer = tk.Frame(self.root, bg=BG, padx=24, pady=12)
        footer.pack(fill="x")

        tk.Button(
            footer,
            text="Reset Defaults (1–5)",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=CARD,
            activebackground=CARD_HOVER,
            activeforeground=TEXT,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
            command=self.reset_defaults,
        ).pack(side="left")

        admin_tag = "Admin" if is_admin() else "Standard"
        tk.Label(
            footer,
            text=f"{admin_tag} • F12 to disconnect",
            font=("Segoe UI", 8),
            fg=MUTED,
            bg=BG,
        ).pack(side="right", pady=6)

    def _refresh_target_label(self):
        exe_name = (self.target.get("exe_name") or "").strip()
        win_title = (self.target.get("window_title") or "").strip()
        if exe_name:
            self.target_label.config(text=f"{exe_name}  (title filter: '{win_title or 'any'}')")
        else:
            self.target_label.config(text=f"Window title contains '{win_title or 'Stage Tour'}'")

    def launch_game(self):
        exe_path = (self.target.get("exe_path") or "").strip()
        if not exe_path:
            messagebox.showinfo(
                "No .EXE Linked",
                "Link Stage Tour's .exe first using Browse .EXE so the app knows what file to launch.",
            )
            self.browse_exe()
            exe_path = (self.target.get("exe_path") or "").strip()
            if not exe_path:
                return

        target_file = Path(exe_path)
        if not target_file.exists():
            messagebox.showerror(
                "Executable Not Found",
                f"Could not find:\n{target_file}\n\nUse Browse .EXE to relink it.",
            )
            return

        try:
            os.startfile(str(target_file))
            self.status_sub.config(text=f"Launching {target_file.name}…")
        except OSError:
            try:
                subprocess.Popen([str(target_file)], cwd=str(target_file.parent))
                self.status_sub.config(text=f"Launching {target_file.name}…")
            except Exception as exc:
                messagebox.showerror("Launch Failed", f"Could not launch game:\n{exc}")

    def browse_exe(self):
        was_connected = self.connected
        if was_connected:
            self.disconnect()

        initial_dir = str(Path(self.target["exe_path"]).parent) if self.target.get("exe_path") else "C:\\"
        path = filedialog.askopenfilename(
            title="Select Stage Tour Executable",
            initialdir=initial_dir,
            filetypes=[("Executable files", "*.exe"), ("All files", "*.*")],
        )
        if not path:
            if was_connected:
                self.connect()
            return

        p = Path(path)
        self.target["exe_path"] = str(p)
        self.target["exe_name"] = p.name.lower()
        save_config(self.target, self.binds)
        self._refresh_target_label()
        messagebox.showinfo("Game Linked", f"Linked executable:\n{p.name}")

        if was_connected:
            self.connect()

    def pick_active_window(self):
        was_connected = self.connected
        if was_connected:
            self.disconnect()

        messagebox.showinfo(
            "Link Focused Window",
            "Click OK, switch to your Stage Tour window within 3 seconds, and keep it focused.",
        )
        self.root.after(3000, lambda: self._capture_foreground_target(was_connected))

    def _capture_foreground_target(self, reconnect: bool):
        hwnd = user32.GetForegroundWindow()
        title = get_window_title(hwnd)
        exe_name = get_window_exe_name(hwnd)

        if not title and not exe_name:
            messagebox.showwarning("No Window Captured", "Could not detect an active window.")
            if reconnect:
                self.connect()
            return

        self.target["exe_name"] = exe_name
        self.target["window_title"] = title
        save_config(self.target, self.binds)
        self._refresh_target_label()
        messagebox.showinfo(
            "Target Linked",
            f"Linked to:\nProcess: {exe_name or '(unknown)'}\nWindow: {title}",
        )
        if reconnect:
            self.connect()

    def start_rebind(self, lane: str, side: str):
        if self.connected:
            self.disconnect()
        if self.capturing:
            old_lane, old_side = self.capturing
            old_btn = self.src_buttons[old_lane] if old_side == "src" else self.dst_buttons[old_lane]
            old_bg = "#242938" if old_side == "src" else "#10131b"
            old_btn.config(text=self.binds[old_lane][old_side].upper(), bg=old_bg)

        self.capturing = (lane, side)
        btn = self.src_buttons[lane] if side == "src" else self.dst_buttons[lane]
        btn.config(text="PRESS KEY…", bg=ACCENT)
        self.root.bind("<Key>", self._on_capture_key)

    def _on_capture_key(self, event):
        if not self.capturing:
            return
        key_name = event.keysym.lower()
        lane, side = self.capturing
        self.capturing = None
        self.root.unbind("<Key>")

        btn = self.src_buttons[lane] if side == "src" else self.dst_buttons[lane]
        rest_bg = "#242938" if side == "src" else "#10131b"

        if key_name == "escape":
            btn.config(text=self.binds[lane][side].upper(), bg=rest_bg)
            return

        self.binds[lane][side] = key_name
        save_config(self.target, self.binds)
        btn.config(text=key_name.upper(), bg=rest_bg)

    def reset_defaults(self):
        if self.connected:
            self.disconnect()
        self.target = dict(DEFAULT_GAME_TARGET)
        self.binds = json.loads(json.dumps(DEFAULT_BINDS))
        save_config(self.target, self.binds)
        self._refresh_target_label()
        for lane, info in self.binds.items():
            self.src_buttons[lane].config(text=info["src"].upper(), bg="#242938")
            self.dst_buttons[lane].config(text=info["dst"].upper(), bg="#10131b")

    def toggle_connect(self):
        if self.connected:
            self.disconnect()
        else:
            self.connect()

    def connect(self):
        game_title = find_target_window_title(self.target)
        if not game_title:
            self.status_dot.itemconfig(self.dot_id, fill=RED)
            self.status_title.config(text="Linked Game Not Found")
            self.status_sub.config(text="Click Launch Game or start it first, then click Connect")
            return

        self._unhook_all()
        self.held.clear()

        for info in self.binds.values():
            src = info["src"].lower()
            dst = info["dst"].lower()
            if src == dst:
                continue

            def make_press(s, d):
                def on_press(e):
                    if self.connected and is_target_focused(self.target):
                        if s not in self.held:
                            self.held.add(s)
                            self._emit_press(d)
                    else:
                        self._emit_press(s)
                return on_press

            def make_release(s, d):
                def on_release(e):
                    if s in self.held:
                        self.held.discard(s)
                        self._emit_release(d)
                    else:
                        self._emit_release(s)
                return on_release

            self.hooks.append(self.keyboard.on_press_key(src, make_press(src, dst), suppress=True))
            self.hooks.append(self.keyboard.on_release_key(src, make_release(src, dst), suppress=True))

        self.hooks.append(self.keyboard.on_press_key("f12", lambda e: self.root.after(0, self.disconnect)))

        self.connected = True
        self.connect_btn.config(text="Disconnect", bg=RED, activebackground="#dc2626")
        self.status_dot.itemconfig(self.dot_id, fill=GREEN)
        self.status_title.config(text="Connected — Linked Game Only")
        self.status_sub.config(text=f"Window found: {game_title}")

    def disconnect(self):
        self.connected = False
        self._unhook_all()
        self.connect_btn.config(text="Connect Game", bg=ACCENT, activebackground=ACCENT_ACTIVE)
        self.status_dot.itemconfig(self.dot_id, fill=AMBER)
        self.status_title.config(text="Disconnected")
        self.status_sub.config(text="Click Connect to hook linked target")

    def _unhook_all(self):
        for s in list(self.held):
            for info in self.binds.values():
                if info["src"].lower() == s:
                    try:
                        self._emit_release(info["dst"].lower())
                    except Exception:
                        pass
        self.held.clear()

        for hook in self.hooks:
            try:
                self.keyboard.unhook(hook)
            except Exception:
                pass
        self.hooks.clear()

    def _poll_status(self):
        if self.connected:
            if not find_target_window_title(self.target):
                self.status_dot.itemconfig(self.dot_id, fill=RED)
                self.status_title.config(text="Target Closed — Waiting")
                self.status_sub.config(text="Keys pass through normally")
            elif is_target_focused(self.target):
                self.status_dot.itemconfig(self.dot_id, fill=GREEN)
                self.status_title.config(text="Active — Linked Game Focused")
                self.status_sub.config(text="Custom keybinds are live")
            else:
                self.status_dot.itemconfig(self.dot_id, fill=AMBER)
                self.status_title.config(text="Paused — Alt-Tabbed")
                self.status_sub.config(text="Keys pass through normally outside the linked game")
        self.root.after(400, self._poll_status)

    def on_close(self):
        self.disconnect()
        self.root.destroy()


def main():
    if os.name == "nt" and not is_admin():
        if relaunch_as_admin():
            sys.exit(0)

    root = tk.Tk()
    StageTourApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
