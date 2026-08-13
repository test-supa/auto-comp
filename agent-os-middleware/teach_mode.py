import time
import json
import threading
import yaml
import os
from pynput import mouse, keyboard
from AppKit import NSWorkspace

from os_drivers.macos_extractor import extract_app_tree_by_name
from os_drivers.pixel_engine import build_pixel_map
from llm_router import call_openrouter

# Prompt to deduce the task from semantic actions
AUTO_LABEL_PROMPT = """
You are the AgentOS Intelligent Task Labeler.
The user just performed a sequence of semantic actions in an application.
Analyze the sequence and deduce what high-level task they just completed (e.g., "send_email", "delete_file", "search_web").
Return ONLY a JSON object with a single key "task_name" containing a short, snake_case filename-friendly label.

Example Sequence:
1. Click Button "Compose"
2. Type "hello@world.com"
3. Click OCR Text "Send"

Example Response:
{
  "task_name": "send_email"
}
"""

class TeachModeRecorder:
    def __init__(self, idle_timeout=15.0):
        self.idle_timeout = idle_timeout
        self.events = []
        self.last_event_time = time.time()
        self.is_recording = True
        
        self.lock = threading.Lock()
        
        # Thread for checking idle timeout
        self.monitor_thread = threading.Thread(target=self._idle_monitor, daemon=True)
        
    def start(self):
        print(f"[TEACH MODE] 🔴 Recording started. Auto-segmentation timeout: {self.idle_timeout}s")
        print("[TEACH MODE] Perform your task. Wait 15 seconds when done to let the AI save the skill.")
        
        self.monitor_thread.start()
        
        # Start listeners
        self.mouse_listener = mouse.Listener(on_click=self.on_click)
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key_press)
        
        self.mouse_listener.start()
        self.keyboard_listener.start()
        
        try:
            while self.is_recording:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self.is_recording = False
        if hasattr(self, 'mouse_listener'):
            self.mouse_listener.stop()
        if hasattr(self, 'keyboard_listener'):
            self.keyboard_listener.stop()
        print("\n[TEACH MODE] ⏹️ Stopped recording.")

    def on_key_press(self, key):
        with self.lock:
            self.last_event_time = time.time()
            try:
                char = key.char
                if char:
                    self.events.append({
                        "type": "key",
                        "char": char,
                        "timestamp": self.last_event_time
                    })
            except AttributeError:
                # Special keys (Tab, Enter, etc)
                key_name = str(key).replace('Key.', '')
                self.events.append({
                    "type": "special_key",
                    "key": key_name,
                    "timestamp": self.last_event_time
                })

    def on_click(self, x, y, button, pressed):
        if not pressed or button != mouse.Button.left:
            return
            
        # Run extraction in a background thread so we don't block the listener
        threading.Thread(target=self._process_click_async, args=(x, y)).start()

    def _process_click_async(self, x, y):
        click_time = time.time()
        with self.lock:
            self.last_event_time = click_time
            
        active_app = NSWorkspace.sharedWorkspace().frontmostApplication()
        app_name = active_app.localizedName() if active_app else "Unknown"
        
        print(f"\n   [TEACH] Click detected at ({x}, {y}) on {app_name}. Extracting semantic target...")
        
        # 1. Quick OS Tree extraction
        flat_dict = extract_app_tree_by_name(app_name) or {}
        
        target_node = None
        # Find which node contains the (x,y) point
        # In a real implementation, we'd do a proper point-in-rect check.
        # For now, we find the smallest node containing the point.
        smallest_area = float('inf')
        for node in flat_dict.values():
            if not node.is_actionable or not node.size or not node.position:
                continue
            
            nx, ny = node.position
            nw, nh = node.size
            if nx <= x <= nx + nw and ny <= y <= ny + nh:
                area = nw * nh
                if area < smallest_area:
                    smallest_area = area
                    target_node = node
                    
        action_data = {
            "type": "click",
            "app": app_name,
            "x": x,
            "y": y,
            "timestamp": click_time
        }
        
        if target_node:
            print(f"      -> Mapped to OS Node: {target_node.role} '{target_node.title or target_node.description}'")
            action_data["target"] = {
                "type": "os_node",
                "role": target_node.role,
                "title": target_node.title,
                "description": target_node.description,
                "xpath": target_node.xpath
            }
        else:
            # Fallback to Pixel Engine if OS tree missed it
            print("      -> Not found in OS tree. Falling back to Pixel Engine (OCR)...")
            pixel_map = build_pixel_map(app_name) or {}
            target_text = None
            
            for item in pixel_map.get("ocr_items", []):
                bx = item["bounds"]["x"]
                by = item["bounds"]["y"]
                bw = item["bounds"]["w"]
                bh = item["bounds"]["h"]
                # Add slight padding for click leniency
                if bx - 5 <= x <= bx + bw + 5 and by - 5 <= y <= by + bh + 5:
                    target_text = item["text"]
                    break
                    
            if target_text:
                print(f"      -> Mapped to OCR Text: '{target_text}'")
                action_data["target"] = {
                    "type": "ocr_text",
                    "text": target_text
                }
            else:
                print(f"      -> No semantic target found. Storing raw coordinates.")
                action_data["target"] = {
                    "type": "raw_coordinate",
                    "x": x,
                    "y": y
                }
                
        with self.lock:
            self.events.append(action_data)

    def _idle_monitor(self):
        """Continuously checks if the idle timeout has been reached."""
        while self.is_recording:
            time.sleep(1)
            chunk = None
            with self.lock:
                if not self.events:
                    continue
                    
                idle_time = time.time() - self.last_event_time
                if idle_time > self.idle_timeout:
                    print(f"\n[TEACH MODE] ⏱️ 15 seconds of inactivity detected. Finalizing chunk...")
                    # Process current events
                    chunk = self.events.copy()
                    self.events.clear()
                    
            if chunk:
                self._process_chunk(chunk)

    def _process_chunk(self, chunk):
        """Consolidates keystrokes and asks LLM to label the task."""
        # 1. Consolidate consecutive keystrokes into 'type' actions
        consolidated = []
        current_text = ""
        
        app_name = "Unknown"
        
        for event in chunk:
            if event["type"] == "click":
                if current_text:
                    consolidated.append({
                        "action": "type",
                        "text": current_text
                    })
                    current_text = ""
                
                app_name = event.get("app", app_name)
                
                step = {"action": "click"}
                if "target" in event:
                    step["target"] = event["target"]
                consolidated.append(step)
                
            elif event["type"] == "key":
                current_text += event["char"]
            elif event["type"] == "special_key":
                if current_text:
                    consolidated.append({
                        "action": "type",
                        "text": current_text
                    })
                    current_text = ""
                consolidated.append({
                    "action": "press_key",
                    "key": event["key"]
                })
                
        if current_text:
            consolidated.append({
                "action": "type",
                "text": current_text
            })
            
        print(f"   [TEACH] Chunk processed into {len(consolidated)} semantic steps.")
        
        # 2. Ask LLM to label it
        steps_json = json.dumps(consolidated, indent=2)
        user_prompt = f"APP: {app_name}\n\nSEMANTIC ACTIONS:\n{steps_json}"
        
        print("   [TEACH] Asking AI to auto-label the task...")
        try:
            response = call_openrouter(AUTO_LABEL_PROMPT, user_prompt, json_mode=True)
            data = json.loads(response)
            task_name = data.get("task_name", f"recorded_task_{int(time.time())}")
        except Exception as e:
            print(f"   [TEACH] LLM labeling failed: {e}")
            task_name = f"recorded_task_{int(time.time())}"
            
        # 3. Save as YAML
        os.makedirs("agents/skills", exist_ok=True)
        filename = f"agents/skills/{app_name.lower().replace(' ', '_')}_{task_name}.yaml"
        
        skill_data = {
            "app_name": app_name,
            "task_name": task_name,
            "steps": consolidated
        }
        
        with open(filename, 'w') as f:
            yaml.dump(skill_data, f, sort_keys=False)
            
        print(f"\n✅ [TEACH MODE] Skill saved successfully: {filename}")
        print("   Ready for next task. Begin clicking/typing when ready...\n")

if __name__ == "__main__":
    recorder = TeachModeRecorder(idle_timeout=15.0)
    recorder.start()
