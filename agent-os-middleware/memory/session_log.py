import os
import json
import time
from datetime import datetime

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_memory")

class SessionLogger:
    def __init__(self):
        os.makedirs(MEMORY_DIR, exist_ok=True)
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = os.path.join(MEMORY_DIR, f"session_log_{session_id}.jsonl")
        
    def log_action(self, step: int, ui_state: dict, action_chosen: dict, success: bool):
        entry = {
            "timestamp": time.time(),
            "datetime": datetime.now().isoformat(),
            "step": step,
            "ui_state_summary": {k: v for k, v in ui_state.items()} if isinstance(ui_state, dict) else ui_state,
            "action": action_chosen,
            "success": success
        }
        with open(self.log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

# Global logger instance
logger = SessionLogger()

def log_session_action(step: int, ui_state, action_chosen: dict, success: bool):
    logger.log_action(step, ui_state, action_chosen, success)
