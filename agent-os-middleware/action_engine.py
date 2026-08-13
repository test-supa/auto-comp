import time
import logging
from pynput.mouse import Controller as MouseController, Button
from pynput.keyboard import Controller as KeyboardController, Key
from schema import UniversalNode

logging.basicConfig(level=logging.INFO)
mouse = MouseController()
keyboard = KeyboardController()

# Complete key mapping — proven from jarvis-native
KEY_MAPPING = {
    "enter": Key.enter,
    "return": Key.enter,
    "tab": Key.tab,
    "space": Key.space,
    "esc": Key.esc,
    "escape": Key.esc,
    "up": Key.up,
    "down": Key.down,
    "left": Key.left,
    "right": Key.right,
    "cmd": Key.cmd,
    "command": Key.cmd,
    "meta": Key.cmd,
    "mac": Key.cmd,
    "ctrl": Key.ctrl,
    "control": Key.ctrl,
    "alt": Key.alt,
    "option": Key.alt,
    "shift": Key.shift,
    "backspace": Key.backspace,
    "delete": Key.backspace,
    "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
    "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
    "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
}


def execute_action(action_dict: dict, node: UniversalNode = None) -> bool:
    """
    Translates the Executor's logical action into physical OS commands.
    Returns True if the task signaled 'done'.
    """
    action = action_dict.get("action")
    print(f"\n[ACTION ENGINE] Executing: {action_dict}")

    if action == "click":
        if node and node.bounds:
            center_x = node.bounds["x"] + (node.bounds["w"] / 2)
            center_y = node.bounds["y"] + (node.bounds["h"] / 2)
            print(f"   -> Clicking at ({center_x}, {center_y})")
            mouse.position = (int(center_x), int(center_y))
            time.sleep(0.1)
            mouse.click(Button.left, 1)
        else:
            print("   -> Error: Node has no bounds to click.")

    elif action == "click_xy":
        x = action_dict.get("x", 0)
        y = action_dict.get("y", 0)
        print(f"   -> Clicking at raw coordinates ({x}, {y})")
        mouse.position = (int(x), int(y))
        time.sleep(0.1)
        mouse.click(Button.left, 1)

    elif action == "type":
        text = action_dict.get("text", "")
        print(f"   -> Typing: '{text}'")
        keyboard.type(text)

    elif action == "press_key":
        key_str = action_dict.get("key", "").lower()
        print(f"   -> Pressing key: {key_str}")
        if key_str in KEY_MAPPING:
            keyboard.press(KEY_MAPPING[key_str])
            keyboard.release(KEY_MAPPING[key_str])
        else:
            keyboard.press(key_str)
            keyboard.release(key_str)

    elif action == "shortcut":
        modifiers = action_dict.get("modifiers", [])
        key_str = action_dict.get("key", "").lower()
        print(f"   -> Pressing shortcut: {'+'.join(modifiers)} + {key_str}")

        pressed_mods = []
        for mod in modifiers:
            mod_lower = mod.lower()
            if mod_lower in KEY_MAPPING:
                keyboard.press(KEY_MAPPING[mod_lower])
                pressed_mods.append(KEY_MAPPING[mod_lower])

        time.sleep(0.05)
        if key_str in KEY_MAPPING:
            keyboard.press(KEY_MAPPING[key_str])
            keyboard.release(KEY_MAPPING[key_str])
        else:
            keyboard.press(key_str)
            keyboard.release(key_str)

        for mod in reversed(pressed_mods):
            keyboard.release(mod)

    elif action == "scroll":
        direction = action_dict.get("direction", "down")
        amount = action_dict.get("amount", 10)
        print(f"   -> Scrolling {direction} by {amount}")
        dy = -amount if direction == "down" else amount
        mouse.scroll(0, dy)

    elif action == "terminal":
        command = action_dict.get("command", "")
        print(f"   -> Executing Terminal Command: {command}")
        import subprocess
        try:
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                print(f"      ✅ Terminal Output: {result.stdout.strip()}")
            else:
                print(f"      ❌ Terminal Error: {result.stderr.strip()}")
        except Exception as e:
            print(f"      ❌ Terminal Exception: {e}")

    elif action == "done":
        print(f"   -> Task Completed: {action_dict.get('message', '')}")
        return True

    return False
