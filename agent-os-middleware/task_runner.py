import json
import sys
import os
from daemon import start_daemon
from knowledge_base import KnowledgeBase

def run_task_file(file_path: str):
    if not os.path.exists(file_path):
        print(f"Error: Task file {file_path} not found.")
        sys.exit(1)

    with open(file_path, "r") as f:
        task_data = json.load(f)

    goal = task_data.get("goal")
    target_app = task_data.get("target_app")
    custom_instructions = task_data.get("custom_instructions", "")
    kb_tags = task_data.get("kb_tags", [])

    if not goal or not target_app:
        print("Error: Task JSON must contain 'goal' and 'target_app'.")
        sys.exit(1)

    print(f"\n--- Running Task: {goal} ---")
    
    # Query Knowledge Base
    kb = KnowledgeBase()
    kb_context = ""
    if kb_tags:
        print(f"Querying Knowledge Base for tags: {kb_tags}")
        kb_context = kb.query_kb(goal, tags=kb_tags)
        if kb_context:
            print("Found relevant context in Knowledge Base.")
        else:
            print("No relevant context found in Knowledge Base.")

    # Run the daemon with the injected context and instructions
    start_daemon(
        task=goal,
        app_name=target_app,
        custom_instructions=custom_instructions,
        kb_context=kb_context
    )

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python task_runner.py <task_file.json>")
        sys.exit(1)
    
    run_task_file(sys.argv[1])
