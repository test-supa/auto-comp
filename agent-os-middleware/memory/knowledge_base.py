import os
import json

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_memory")
KB_FILE = os.path.join(MEMORY_DIR, "knowledge_base.json")

class KnowledgeBase:
    def __init__(self):
        os.makedirs(MEMORY_DIR, exist_ok=True)
        self.kb = self._load_kb()

    def _load_kb(self):
        if os.path.exists(KB_FILE):
            with open(KB_FILE, "r") as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    return {}
        return {}

    def _save_kb(self):
        with open(KB_FILE, "w") as f:
            json.dump(self.kb, f, indent=2)

    def get_app_knowledge(self, app_name: str) -> str:
        app_data = self.kb.get(app_name, {})
        patterns = app_data.get("patterns", [])
        if not patterns:
            return ""
        return "\n".join(patterns)

    def add_app_pattern(self, app_name: str, pattern: str):
        if app_name not in self.kb:
            self.kb[app_name] = {"patterns": []}
        
        if pattern not in self.kb[app_name]["patterns"]:
            self.kb[app_name]["patterns"].append(pattern)
            self._save_kb()

kb = KnowledgeBase()

def get_knowledge(app_name: str) -> str:
    return kb.get_app_knowledge(app_name)

def add_knowledge(app_name: str, pattern: str):
    kb.add_app_pattern(app_name, pattern)
