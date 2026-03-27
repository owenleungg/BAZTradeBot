import json
import ctypes
import sys
from pathlib import Path
from typing import Optional

import pyautogui
import pytesseract
from telegram import Bot

# --- DPI (Windows) ---
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

PACKAGE_DIR = Path(__file__).resolve().parent
# When frozen (PyInstaller), code lives under _internal/ — keep config/output/Tesseract next to the .exe.
if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = PACKAGE_DIR.parent
CONFIG_PATH = str(PROJECT_ROOT / "config.json")
OUTPUT_DIR = PROJECT_ROOT / "output"
# OCR pipeline dumps when ROBLOX_MACRO_OCR_DEBUG=1 (see fairness_detection._maybe_debug_save)
DEBUG_OCR_DIR = OUTPUT_DIR / "debug_ocr"


def find_bundled_tesseract_exe() -> Optional[Path]:
    for sub in ("Tesseract-OCR", "tesseract-ocr"):
        candidate = PROJECT_ROOT / sub / "tesseract.exe"
        if candidate.is_file():
            return candidate
    return None


def resolve_tesseract_path(user_value: Optional[str]) -> str:
    if user_value and str(user_value).strip():
        p = Path(user_value.strip())
        if p.is_file():
            return str(p.resolve())
    bundled = find_bundled_tesseract_exe()
    if bundled:
        return str(bundled.resolve())
    if user_value and str(user_value).strip():
        return str(Path(user_value.strip()))
    return str(PROJECT_ROOT / "Tesseract-OCR" / "tesseract.exe")


TESSERACT_PATH = resolve_tesseract_path(None)
TELEGRAM_BOT_TOKEN = "your_token"
TELEGRAM_CHAT_ID = "your_id"
HOTBAR_KEY = "3"
BATCH_WAIT_MINUTES = 30
SETTLE_TIME = 2
AUTO_TRADE_ENABLED = False
AFK_JUMP_ENABLED = True

CALIBRATED_COORDS = {"accept": None, "decline": None, "more": None}
SCRIPT_SHOULD_STOP = False
bot_thread = None
START_BATCH_NOW = False
bot = None

W, H = pyautogui.size()
MENU_REGION = (
    int(W * 0.4),
    int(H * 0.15),
    int(W * 0.2),
    int(H * 0.2),
)
FAILURE_REGION = (
    int(W * 0.4427),
    int(H * 0.175),
    int(W * 0.1146),
    int(H * 0.08),
)

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def load_config():
    global TESSERACT_PATH, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, HOTBAR_KEY, \
        BATCH_WAIT_MINUTES, SETTLE_TIME, bot, AUTO_TRADE_ENABLED, AFK_JUMP_ENABLED
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        TESSERACT_PATH = resolve_tesseract_path(cfg.get("TESSERACT_PATH"))
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
        TELEGRAM_BOT_TOKEN = cfg.get("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN)
        TELEGRAM_CHAT_ID = cfg.get("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID)
        HOTBAR_KEY = cfg.get("HOTBAR_KEY", HOTBAR_KEY)
        BATCH_WAIT_MINUTES = int(cfg.get("BATCH_WAIT_MINUTES", 30))
        SETTLE_TIME = int(cfg.get("SETTLE_TIME", 2))
        AUTO_TRADE_ENABLED = cfg.get("AUTO_TRADE_ENABLED", False)
        AFK_JUMP_ENABLED = cfg.get("AFK_JUMP_ENABLED", True)
        bot = Bot(token=TELEGRAM_BOT_TOKEN)
    except Exception:
        print("[*] Starting with default config (or config.json missing)")
        bot = Bot(token=TELEGRAM_BOT_TOKEN)


def save_config(config):
    global TESSERACT_PATH, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, HOTBAR_KEY, \
        BATCH_WAIT_MINUTES, SETTLE_TIME, bot, AUTO_TRADE_ENABLED, AFK_JUMP_ENABLED

    TESSERACT_PATH = resolve_tesseract_path(config.get("TESSERACT_PATH"))
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
    TELEGRAM_BOT_TOKEN = config.get("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN)
    TELEGRAM_CHAT_ID = config.get("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID)
    HOTBAR_KEY = config.get("HOTBAR_KEY", HOTBAR_KEY)
    BATCH_WAIT_MINUTES = int(config.get("BATCH_WAIT_MINUTES", 30))
    SETTLE_TIME = int(config.get("SETTLE_TIME", 2))
    AUTO_TRADE_ENABLED = config.get("AUTO_TRADE_ENABLED", False)
    AFK_JUMP_ENABLED = config.get("AFK_JUMP_ENABLED", True)

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "TESSERACT_PATH": TESSERACT_PATH,
            "TELEGRAM_BOT_TOKEN": TELEGRAM_BOT_TOKEN,
            "TELEGRAM_CHAT_ID": TELEGRAM_CHAT_ID,
            "HOTBAR_KEY": HOTBAR_KEY,
            "BATCH_WAIT_MINUTES": BATCH_WAIT_MINUTES,
            "SETTLE_TIME": SETTLE_TIME,
            "AUTO_TRADE_ENABLED": AUTO_TRADE_ENABLED,
            "AFK_JUMP_ENABLED": AFK_JUMP_ENABLED,
        }, f, indent=2)


if not Path(TESSERACT_PATH).is_file():
    print(f"[!] Tesseract not found: {TESSERACT_PATH}")
    print("    Add a portable build under Tesseract-OCR\\ (see VENDOR_TESSERACT.txt).")

print(f"[*] Display detected: {W}x{H}. Regions adjusted proportionally.")
