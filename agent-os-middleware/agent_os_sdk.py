import time
from os_drivers.macos_extractor import extract_app_tree_by_name
from action_engine import execute_action

class AgentOS:
    """
    Sandboxed Python SDK for AgentOS.
    Allows users to write robust procedural scripts (Skills) 
    without interacting directly with the proprietary engine core.
    """
    
    def __init__(self, app_name: str):
        self.app_name = app_name
        self._current_ui_map = {}

    def _refresh_ui(self):
        """Privately fetches the latest UI tree to map node IDs to physical bounds."""
        print(f"[SDK] Refreshing UI tree for {self.app_name}...")
        self._current_ui_map = extract_app_tree_by_name(self.app_name)
        if not self._current_ui_map:
            print(f"[SDK Error] Failed to extract UI tree for {self.app_name}")
            self._current_ui_map = {}

    def click(self, node_id: str):
        """Clicks on a specific UI element by its ID."""
        self._refresh_ui()
        node = self._current_ui_map.get(str(node_id))
        if not node:
            print(f"[SDK Error] Node ID {node_id} not found on screen.")
            return False
            
        action = {"action": "click", "node_id": str(node_id)}
        execute_action(action, node=node)
        return True

    def click_by_title(self, title_substring: str):
        """Finds a node whose title/description contains the substring and clicks it."""
        self._refresh_ui()
        target_node = None
        for node in self._current_ui_map.values():
            if (node.title and title_substring.lower() in node.title.lower()) or \
               (node.description and title_substring.lower() in node.description.lower()):
                target_node = node
                break
                
        if not target_node:
            print(f"[SDK Error] No node found matching title: {title_substring}")
            return False
            
        action = {"action": "click", "node_id": str(target_node.id)}
        execute_action(action, node=target_node)
        return True

    def type(self, text: str):
        """Types text into the currently focused element."""
        action = {"action": "type", "text": text}
        execute_action(action)
        return True

    def press_key(self, key: str):
        """Presses a specific key (e.g., 'enter', 'tab')."""
        action = {"action": "press_key", "key": key}
        execute_action(action)
        return True

    def shortcut(self, modifiers: list, key: str):
        """Executes a keyboard shortcut (e.g., ['cmd'], 'c')."""
        action = {"action": "shortcut", "modifiers": modifiers, "key": key}
        execute_action(action)
        return True
        
    def scroll(self, direction: str = "down", amount: int = 10):
        """Scrolls the mouse wheel."""
        action = {"action": "scroll", "direction": direction, "amount": amount}
        execute_action(action)
        return True

    def terminal(self, command: str):
        """Executes a secure background shell command."""
        action = {"action": "terminal", "command": command}
        execute_action(action)
        return True
        
    def sleep(self, seconds: float):
        """Helper to wait for UI transitions."""
        time.sleep(seconds)
