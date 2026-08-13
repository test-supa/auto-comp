import time
import logging
from pynput.mouse import Controller as MouseController, Button
from pynput.keyboard import Controller as KeyboardController, Key

logging.basicConfig(level=logging.INFO)
mouse = MouseController()
keyboard = KeyboardController()

KEY_MAPPING = {
    "enter": Key.enter,
    "tab": Key.tab,
    "space": Key.space,
    "esc": Key.esc,
    "up": Key.up,
    "down": Key.down,
    "left": Key.left,
    "right": Key.right,
    "cmd": Key.cmd,
    "ctrl": Key.ctrl,
    "alt": Key.alt,
    "shift": Key.shift,
    "backspace": Key.backspace,
    "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
    "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
    "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
}

def execute_action(action_json, ui_tree=None):
    """Executes a parsed JSON action from the LLM."""
    action_type = action_json.get("action")
    
    if action_type == "click":
        node_id = action_json.get("node_id")
        bounds = _find_bounds_for_node(ui_tree, node_id) if ui_tree else None
        
        # If the dashboard passes direct x,y
        if "x" in action_json and "y" in action_json:
            bounds = {"x": action_json["x"], "y": action_json["y"], "w": 0, "h": 0}

        if bounds:
            # Click the center of the node
            target_x = bounds["x"] + (bounds["w"] // 2)
            target_y = bounds["y"] + (bounds["h"] // 2)
            logging.info(f"Clicking on {target_x}, {target_y}")
            mouse.position = (target_x, target_y)
            time.sleep(0.1)
            mouse.click(Button.left, 1)
        else:
            logging.warning(f"Could not find bounds for node {node_id}")
            
    elif action_type == "type":
        text = action_json.get("text", "")
        logging.info(f"Typing text: {text}")
        keyboard.type(text)
        
    elif action_type == "press_key":
        key_str = action_json.get("key", "").lower()
        logging.info(f"Pressing key: {key_str}")
        if key_str in KEY_MAPPING:
            keyboard.press(KEY_MAPPING[key_str])
            keyboard.release(KEY_MAPPING[key_str])
        else:
            # For normal characters
            keyboard.press(key_str)
            keyboard.release(key_str)
            
    elif action_type == "shortcut":
        modifiers = action_json.get("modifiers", [])
        key_str = action_json.get("key", "").lower()
        logging.info(f"Pressing shortcut: {'+'.join(modifiers)} + {key_str}")
        
        pressed_mods = []
        for mod in modifiers:
            if mod in KEY_MAPPING:
                keyboard.press(KEY_MAPPING[mod])
                pressed_mods.append(KEY_MAPPING[mod])
                
        time.sleep(0.05)
        if key_str in KEY_MAPPING:
            keyboard.press(KEY_MAPPING[key_str])
            keyboard.release(KEY_MAPPING[key_str])
        else:
            keyboard.press(key_str)
            keyboard.release(key_str)
            
        for mod in reversed(pressed_mods):
            keyboard.release(mod)

    elif action_type == "scroll":
        direction = action_json.get("direction", "down")
        amount = action_json.get("amount", 10)
        logging.info(f"Scrolling {direction} by {amount}")
        dy = -amount if direction == "down" else amount
        mouse.scroll(0, dy)

def _find_bounds_for_node(node, target_id):
    if not node:
        return None
    if node.get("id") == target_id and "bounds" in node:
        return node["bounds"]
    for child in node.get("children", []):
        result = _find_bounds_for_node(child, target_id)
        if result:
            return result
    return None
