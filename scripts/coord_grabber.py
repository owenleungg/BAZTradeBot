import pyautogui
import time

print("Point at a button and wait 3 seconds...")
try:
    while True:
        time.sleep(3)
        x, y = pyautogui.position()
        print(f"Current Mouse Position: ({x}, {y})")
except KeyboardInterrupt:
    print("\nDone.")