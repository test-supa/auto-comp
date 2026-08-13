import time
import json
import logging
from brain import decide_next_action
from executor import execute_action

logging.basicConfig(level=logging.INFO, format='%(message)s')

mock_states = [
    # State 1: Desktop
    json.dumps({"role": "AXWindow", "title": "Desktop"}),
    # State 2: Spotlight is open
    json.dumps({"role": "AXWindow", "title": "Spotlight", "children": [{"role": "AXTextField", "title": "Search"}]}),
    # State 3: WhatsApp is open
    json.dumps({"role": "AXWindow", "title": "WhatsApp", "children": [{"role": "AXList", "title": "Chats"}, {"role": "AXTextField", "title": "Search or start new chat"}]}),
    # State 4: Scrolled 30 times, contact selected
    json.dumps({"role": "AXWindow", "title": "WhatsApp", "children": [{"role": "AXStaticText", "title": "Contact 31"}, {"role": "AXTextField", "title": "Type a message"}]}),
    # State 5: Typed Hi
    json.dumps({"role": "AXWindow", "title": "WhatsApp", "children": [{"role": "AXTextField", "title": "Hi"}]}),
]

def run_test_command(command_text):
    logging.info(f"USER COMMAND: '{command_text}'\n" + "="*50)
    
    for step, ui_tree_json in enumerate(mock_states):
        logging.info(f"\n--- STEP {step + 1} ---")
        logging.info(f"Jarvis Sees: {json.loads(ui_tree_json).get('title')} Window")
        
        # Brain Decision
        logging.info("Jarvis is thinking...")
        action = decide_next_action(command_text, ui_tree_json)
        
        logging.info(f"Jarvis Decided Action: {action}")
        
        # We don't execute physical pynput during the mock test to avoid crashing headless
        # execute_action(action, json.loads(ui_tree_json))
        time.sleep(1)

if __name__ == "__main__":
    run_test_command("Open WhatsApp, scroll down to the 30th number, select it, and write hi.")
