import os
import json

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_memory")
HISTORY_FILE = os.path.join(MEMORY_DIR, "task_history.json")

class TaskHistory:
    def __init__(self):
        os.makedirs(MEMORY_DIR, exist_ok=True)
        self.history = self._load_history()

    def _load_history(self):
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, "r") as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    return []
        return []

    def _save_history(self):
        with open(HISTORY_FILE, "w") as f:
            json.dump(self.history, f, indent=2)

    def log_completed_task(self, task: str, app_name: str, steps: list, success: bool):
        entry = {
            "task": task,
            "app_name": app_name,
            "steps": steps,
            "success": success
        }
        self.history.append(entry)
        self._save_history()
        
    def get_past_tasks(self, app_name: str) -> list:
        return [t for t in self.history if t.get("app_name") == app_name]

history = TaskHistory()

def log_task(task: str, app_name: str, steps: list, success: bool):
    history.log_completed_task(task, app_name, steps, success)

def get_history(app_name: str) -> list:
    return history.get_past_tasks(app_name)
