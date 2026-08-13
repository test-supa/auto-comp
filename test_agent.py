import time
import json
import logging
from node_extractor import get_ui_tree
from brain import decide_next_action
from executor import execute_action

logging.basicConfig(level=logging.INFO)

def run_test_command(command_text, max_steps=5):
    logging.info(f"Starting test run for command: '{command_text}'")
    
    for step in range(max_steps):
        logging.info(f"--- Step {step + 1} ---")
        
        # 1. Extract UI Tree
        ui_tree_json = get_ui_tree()
        ui_tree = json.loads(ui_tree_json)
        
        if "error" in ui_tree:
            logging.error(f"UI Error: {ui_tree['error']}")
            # We can't proceed without a UI tree, but let's see what the brain does anyway
            
        # 2. Brain Decision
        logging.info("Thinking...")
        action = decide_next_action(command_text, ui_tree_json)
        logging.info(f"Jarvis decided to: {action}")
        
        # 3. Action Execution
        if action.get("action") == "speak":
            logging.info(f"Jarvis says: {action.get('text', '')}")
            break # Stop if it's just speaking/done
        else:
            execute_action(action, ui_tree)
            
        time.sleep(2) # Pause for UI to update

if __name__ == "__main__":
    run_test_command("Open WhatsApp and scroll below to go to the numbers below and then scroll at least 30 numbers and then go and pick any of them and write hi.")
