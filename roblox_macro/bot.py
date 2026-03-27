import asyncio
import random
import threading
import time

import cv2
import numpy as np
import pydirectinput
import pyautogui
import pytesseract
from pynput import mouse

from . import config
from .fairness_detection import calibrate_menu_region, capture_region, extract_fairness


def _ui_update(callback, key, value):
    if callback:
        try:
            callback(key, value)
        except Exception:
            pass


def get_click_coords(button_name):
    print(f"\n🎯 CALIBRATION: Please click the center of the [{button_name.upper()}] button...")

    clicked_pos = None

    def on_click(x, y, button, pressed):
        nonlocal clicked_pos
        if pressed and button == mouse.Button.left:
            clicked_pos = (int(x), int(y))
            return False

    with mouse.Listener(on_click=on_click) as listener:
        listener.join()

    print(f"✅ Captured {button_name} at: {clicked_pos}")
    return clicked_pos


def run_calibration():
    print("\n" + "!" * 50)
    print("INITIALIZING HARDWARE CALIBRATION")
    print("Make sure Roblox is visible and the Trade Stand is open.")
    print("!" * 50)

    config.CALIBRATED_COORDS["accept"] = get_click_coords("Accept")
    config.CALIBRATED_COORDS["decline"] = get_click_coords("Decline")
    config.CALIBRATED_COORDS["more"] = get_click_coords("More")

    print("\n🚀 Calibration complete. Proceeding to batch...")


def is_add_failed_present():
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    debug_path = config.OUTPUT_DIR / "failure_debug_clean.png"

    screenshot = pyautogui.screenshot(region=config.FAILURE_REGION)
    img = np.array(screenshot)

    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)

    cv2.imwrite(str(debug_path), thresh)

    text = pytesseract.image_to_string(thresh, config="--psm 7").lower().strip()

    failure_indicators = ["fail", "fal", "led", "fai", "lod", "eni"]

    if any(word in text for word in failure_indicators):
        print(f"[!] REJECTION CONFIRMED: Found indicator in '{text}'")
        return True
    else:
        print(f"[*] No rejection indicators found in '{text}'")
    return False


def robust_click(button_key):
    coords = config.CALIBRATED_COORDS.get(button_key)
    if not coords:
        print(f"[!] ERROR: {button_key} not calibrated!")
        return

    x, y = coords
    pyautogui.moveTo(x, y, duration=0.2)
    pydirectinput.moveRel(2, 2, relative=True)
    pydirectinput.moveRel(-2, -2, relative=True)
    time.sleep(0.1)
    pydirectinput.mouseDown()
    time.sleep(0.1)
    pydirectinput.mouseUp()


def print_setup_instructions():
    print("\n" + "=" * 60)
    print("🚀 ROBLOX TRADE BOT: PRE-FLIGHT CHECKLIST")
    print("=" * 60)

    print("1. 📍 POSITION: Stand directly in front of the Trade Post.")
    print("2. 🎯 ALIGNMENT: Face the 'Add More' button on the 3D stand.")
    print("3. 🐾 INVENTORY: Ensure the pet you want to trade is in SLOT 3.")

    print("-" * 60)
    print("🛠️  INTERACTIVE CALIBRATION STEP:")
    print("    - The script will ask you to click the buttons in-game.")
    print("    - Ensure the Roblox window is focused when you click.")
    print("    - This allows the bot to work on any monitor/laptop screen.")

    print("-" * 60)
    print(f"⏳ BATCH DELAY: {config.BATCH_WAIT_MINUTES} minutes (with Random Anti-AFK Jumps).")
    print("=" * 60 + "\n")


async def handle_trade_session(
    trade_num, last_update_id=0, add_more_count=0, on_ui_update=None
):
    if config.SCRIPT_SHOULD_STOP:
        print(f"[!] Stop signal received before trade session {trade_num}")
        _ui_update(on_ui_update, "last_action", "Stop requested")
        return last_update_id, "stop"

    try:
        updates = await config.bot.get_updates(timeout=1)
        if updates:
            last_update_id = updates[-1].update_id
    except Exception:
        pass

    print(f"\n[Trade {trade_num}/10] Waiting {config.SETTLE_TIME}s for NPC to settle...")
    _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: waiting for NPC")
    await asyncio.sleep(config.SETTLE_TIME)

    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    shot_path = str(config.OUTPUT_DIR / "current_trade.png")
    pyautogui.screenshot(shot_path, region=config.MENU_REGION)
    try:
        with open(shot_path, "rb") as photo:
            await config.bot.send_photo(
                chat_id=config.TELEGRAM_CHAT_ID,
                photo=photo,
                caption=f"NPC {trade_num}/10\n(a) Accept, (d) Decline, (m) More",
            )
    except Exception as e:
        print(f"Telegram error: {e}")

    if config.AUTO_TRADE_ENABLED:
        print("[*] Auto trade active. Evaluating offer...")

        img = capture_region(config.MENU_REGION)
        fairness = extract_fairness(img)

        if fairness is None:
            print("[!] Fairness bar NOT found. Attempting emergency pet re-equip...")
            pydirectinput.press(config.HOTBAR_KEY)
            await asyncio.sleep(2.5)

            img = capture_region(config.MENU_REGION)
            fairness = extract_fairness(img)

            if fairness is not None:
                print("[+] Success! Fairness detected after re-equipping.")
            else:
                print("[!] Still no fairness bar. Proceeding with safety decline.")

        threshold_map = {0: 0.52, 1: 0.65, 2: 0.70}
        current_threshold = threshold_map.get(add_more_count, 0.75)

        if fairness is None:
            cmd = "d"

        elif fairness > current_threshold:
            print(f"[*] Fairness {fairness:.2%} > {current_threshold:.0%}. ACCEPTING.")
            cmd = "a"

        elif add_more_count < 2:
            print(f"[*] Fairness {fairness:.2%} <= {current_threshold:.0%}. Requesting more.")
            cmd = "m"
            add_more_count += 1

        else:
            print(f"[*] Final offer {fairness:.2%} failed {current_threshold:.0%} limit. DECLINING.")
            cmd = "d"
    else:
        cmd = ""
        last_heartbeat_jump = time.time()
        print("[*] Waiting for your command. Anti-AFK is ACTIVE.")

        while True:
            try:
                updates = await config.bot.get_updates(offset=last_update_id + 1, timeout=20)

                for update in updates:
                    last_update_id = update.update_id
                    if update.message and update.message.text:
                        cmd = update.message.text.lower().strip()
                        if cmd in ["a", "d", "m"]:
                            break

                if cmd:
                    break

                if (time.time() - last_heartbeat_jump) > 300 and config.AFK_JUMP_ENABLED:
                    print("[*] In-Trade Heartbeat: Jumping to stay connected...")
                    pydirectinput.press("space")
                    last_heartbeat_jump = time.time()

            except Exception as e:
                print(f"[!] Connection hiccup: {e}. Retrying...")
                await asyncio.sleep(5)
        if not cmd:
            cmd = "d"

    if cmd == "a":
        robust_click("accept")
        _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: accepted")
        return last_update_id, "accept"

    elif cmd == "d":
        robust_click("decline")
        _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: declined")
        return last_update_id, "decline"

    elif cmd == "m":
        robust_click("more")
        _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: requested more")
        print("[*] Clicked More. Checking for NPC rejection...")
        await asyncio.sleep(1.2)
        if is_add_failed_present():
            print("[!] NPC rejected and left.")
            _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: NPC rejected")
            return last_update_id, "decline"

        return await handle_trade_session(
            trade_num, last_update_id, add_more_count, on_ui_update
        )

    _ui_update(on_ui_update, "last_action", f"Trade {trade_num}: failed")
    return last_update_id, "fail"


async def active_sleep(minutes, on_ui_update=None):
    if config.SCRIPT_SHOULD_STOP:
        return
    if minutes <= 0 or config.START_BATCH_NOW:
        config.START_BATCH_NOW = False
        _ui_update(on_ui_update, "next_batch", "Now")
        return

    print(f"[*] Entering Anti-AFK mode for {minutes}m...")
    end_time = time.time() + (minutes * 60)
    next_jump = time.time() + random.randint(120, 360)
    previous_next_batch_text = None

    while time.time() < end_time:
        if config.SCRIPT_SHOULD_STOP or config.START_BATCH_NOW:
            config.START_BATCH_NOW = False
            print("[!] Batch start requested, exiting sleep")
            _ui_update(on_ui_update, "next_batch", "Now")
            return
        remaining_seconds = max(0, int(end_time - time.time()))
        mins, secs = divmod(remaining_seconds, 60)
        next_batch_text = f"{mins:02d}:{secs:02d}"
        if next_batch_text != previous_next_batch_text:
            _ui_update(on_ui_update, "next_batch", next_batch_text)
            previous_next_batch_text = next_batch_text
        if time.time() >= next_jump:
            if config.AFK_JUMP_ENABLED:
                pydirectinput.press("space")
                m_left = int((end_time - time.time()) / 60)
                print(f"[*] Anti-AFK Jump triggered. ~{m_left}m remaining.")
            next_jump = time.time() + random.randint(120, 360)
            print(f"[*] Next jump in {int((next_jump - time.time()) / 60)}m {int((next_jump - time.time()) % 60)}s...")
        await asyncio.sleep(1)


async def main_async(on_ui_update=None):
    print_setup_instructions()
    run_calibration()

    if config.SCRIPT_SHOULD_STOP:
        print("[!] Bot execution halted during setup.")
        return

    current_update_id = 0

    while not config.SCRIPT_SHOULD_STOP:
        _ui_update(on_ui_update, "last_action", "Waiting for next batch")
        await active_sleep(config.BATCH_WAIT_MINUTES, on_ui_update)

        if config.SCRIPT_SHOULD_STOP:
            break

        print(f"\n{'=' * 20}\n🚀 STARTING TRADE BATCH\n{'=' * 20}")
        _ui_update(on_ui_update, "next_batch", "In progress")
        _ui_update(on_ui_update, "last_action", "Starting trade batch")

        derived = calibrate_menu_region()
        if derived:
            config.MENU_REGION = derived
        else:
            print("[!] Could not auto-detect menu. Using proportional fallback.")
            W, H = pyautogui.size()
            config.MENU_REGION = (int(W * 0.4), int(H * 0.15), int(W * 0.2), int(H * 0.2))

        print("[*] Equipping pet for the batch...")
        pydirectinput.press(config.HOTBAR_KEY)
        pet_is_equipped = True
        await asyncio.sleep(2)

        for i in range(1, 11):
            if config.SCRIPT_SHOULD_STOP:
                break

            current_update_id, status = await handle_trade_session(
                i, current_update_id, 0, on_ui_update
            )

            if status == "stop":
                config.SCRIPT_SHOULD_STOP = True
                break

            if status == "accept":
                pet_is_equipped = False
                if i < 10:
                    print(f"[*] Trade {i} accepted. Re-equipping pet for NPC {i + 1}...")
                    await asyncio.sleep(3)
                    pydirectinput.press(config.HOTBAR_KEY)
                    pet_is_equipped = True
                else:
                    print(f"[*] Trade {i} (Last) accepted. No re-equip needed.")
            else:
                print(f"[*] Trade {i} {status}. Pet is still equipped.")
                pet_is_equipped = True

            await asyncio.sleep(3)

        if pet_is_equipped and not config.SCRIPT_SHOULD_STOP:
            print("[*] Batch finished. Putting pet away for the sleep period...")
            pydirectinput.press(config.HOTBAR_KEY)
            pet_is_equipped = False
        _ui_update(on_ui_update, "last_action", "Batch completed")

    print("\n" + "!" * 40)
    print("[*] BOT COMPLETELY TERMINATED. Ready for a fresh start.")
    print("!" * 40 + "\n")
    _ui_update(on_ui_update, "next_batch", "—")
    _ui_update(on_ui_update, "last_action", "Stopped")


def start_bot_thread(on_ui_update=None):
    if config.bot_thread and config.bot_thread.is_alive():
        print("[!] Bot already running")
        return

    config.SCRIPT_SHOULD_STOP = False

    def runner():
        try:
            asyncio.run(main_async(on_ui_update))
        except Exception as e:
            print(f"[!] Bot thread error: {e}")
            _ui_update(on_ui_update, "last_action", "Error")

    config.bot_thread = threading.Thread(target=runner, daemon=True)
    config.bot_thread.start()
    print("[*] Bot thread started")


def stop_bot_thread():
    config.SCRIPT_SHOULD_STOP = True
    print("[*] Stop signal sent")
