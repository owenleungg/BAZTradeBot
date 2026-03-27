import cv2
import numpy as np
import pyautogui
import time
import os
import sys


def _maybe_debug_save(name, img):
    if not os.environ.get("ROBLOX_MACRO_OCR_DEBUG"):
        return
    from . import config

    config.DEBUG_OCR_DIR.mkdir(parents=True, exist_ok=True)
    path = config.DEBUG_OCR_DIR / f"{name}.png"
    cv2.imwrite(str(path), img)
    print(f"  [debug] saved → {path}")


def get_path(relative_path, is_resource=True):
    """
    is_resource=True: bundled assets (e.g. under repo assets/ or EXE _MEIPASS/assets).
    is_resource=False: writable files next to the executable or repo root.
    """
    rel = relative_path.replace("\\", "/").lstrip("/")
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS, "assets") if is_resource else os.path.dirname(sys.executable)
    else:
        pkg_dir = os.path.dirname(os.path.abspath(__file__))
        repo_root = os.path.dirname(pkg_dir)
        base = os.path.join(repo_root, "assets") if is_resource else repo_root
    return os.path.join(base, rel)


TEMPLATE_PATH = get_path("bar_template.png", is_resource=True)
_bar_template = None


def get_template(target_width):
    global _bar_template
    if _bar_template is None:
        raw = cv2.imread(TEMPLATE_PATH)
        if raw is None:
            raise FileNotFoundError(f"Could not load template: {TEMPLATE_PATH}")
        scale = target_width / raw.shape[1]
        new_w = int(raw.shape[1] * scale)
        new_h = int(raw.shape[0] * scale)
        _bar_template = cv2.resize(raw, (new_w, new_h))
    return _bar_template


def calibrate_menu_region():
    template = cv2.imread(TEMPLATE_PATH)
    if template is None:
        raise FileNotFoundError(f"Could not load template: {TEMPLATE_PATH}")

    screenshot = pyautogui.screenshot()
    img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

    result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    if max_val < 0.6:
        print("[!] Could not find bar on screen. Is the trade menu open?")
        return None

    bar_x, bar_y = max_loc
    th, tw = template.shape[:2]

    padding_left = int(tw * 0.1)
    padding_right = int(tw * 0.1)
    padding_top = int(th * 2)
    padding_bottom = int(th * 3)

    region = (
        bar_x - padding_left,
        bar_y - padding_top,
        tw + padding_left + padding_right,
        th + padding_top + padding_bottom,
    )
    return region


def extract_fairness(img):
    template = get_template(img.shape[1])
    th, tw = template.shape[:2]

    result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    if max_val < 0.5:
        print("  [fairness] ✗ bar not found in screenshot")
        return None

    bx, by = max_loc
    bar_cropped = img[by:by + th, bx:bx + tw]
    _maybe_debug_save("fairness_1_bar_crop", bar_cropped)

    hsv = cv2.cvtColor(bar_cropped, cv2.COLOR_BGR2HSV)
    face_red1 = cv2.inRange(hsv, np.array([0, 120, 120]), np.array([10, 255, 255]))
    face_red2 = cv2.inRange(hsv, np.array([170, 120, 120]), np.array([180, 255, 255]))
    face_yellow = cv2.inRange(hsv, np.array([20, 120, 120]), np.array([35, 255, 255]))
    mask_face = cv2.bitwise_or(face_red1, cv2.bitwise_or(face_red2, face_yellow))
    _maybe_debug_save("fairness_2_face_mask", mask_face)

    contours, _ = cv2.findContours(mask_face, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        print("  [fairness] ✗ no face contours found")
        return None

    def face_score(c):
        fx, fy, fw, fh = cv2.boundingRect(c)
        if fh == 0:
            return 0
        if fw > tw * 0.3:
            return 0
        if fw < 5 or fh < 5:
            return 0
        aspect = fw / fh
        return 1 / (abs(aspect - 1.0) + 0.01)

    face = max(contours, key=face_score)
    fx, fy, fw, fh = cv2.boundingRect(face)
    face_center_x = fx + fw // 2
    percentage = face_center_x / tw

    overlay = bar_cropped.copy()
    cv2.rectangle(overlay, (fx, fy), (fx + fw, fy + fh), (0, 255, 0), 2)
    cv2.line(
        overlay,
        (face_center_x, 0),
        (face_center_x, bar_cropped.shape[0]),
        (0, 255, 0),
        1,
    )
    _maybe_debug_save("fairness_3_overlay", overlay)

    return percentage


def capture_region(region):
    screenshot = pyautogui.screenshot(region=region)
    img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
    return img


if __name__ == "__main__":
    print("Switch to Roblox — capturing in 3s...")
    time.sleep(1)
    derived = calibrate_menu_region()
    if not derived:
        print("Fairness check aborted (no menu region).")
        raise SystemExit(1)
    img = capture_region(derived)
    fairness = extract_fairness(img)
    print("\n========== RESULTS ==========")
    print(f"Fairness: {fairness:.2%}" if fairness is not None else "Fairness: N/A")
