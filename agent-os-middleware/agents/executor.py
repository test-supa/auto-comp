import json
from typing import List, Dict, Any
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from schema import UniversalNode
from agents.llm_client import call_openrouter

from memory.task_history import get_history

EXECUTOR_PROMPT = """
You are the Executor Agent of an AgentOS Middleware Daemon.
You will receive a PRUNED list of highly actionable Universal Nodes and a Task (which is the current step).
You must decide the single next physical action to take to progress the task.

Each node now includes rich context:
- "xpath": The hierarchical tree path (e.g., "Window > Sidebar > Mailboxes > Inbox > Button"). Use this to understand WHAT the element is.
- "spatial_context": Where the element is relative to nearby named elements (e.g., "below 'Search'"). Use this to disambiguate similar elements.

IMPORTANT: If 'CUSTOM INSTRUCTIONS' or 'KNOWLEDGE BASE CONTEXT' are provided, you MUST strictly adhere to them.

You will also receive past successful task history. Use it to learn how similar tasks were solved.

Allowed Actions:
1. "click" - Clicks on a node by ID. Provide "node_id".
   Example: {"action": "click", "node_id": "12"}

2. "click_xy" - Clicks at raw screen coordinates. Use ONLY when you cannot find a matching node in the OS tree but the Pixel/OCR Map shows the element exists at specific coordinates.
   Example: {"action": "click_xy", "x": 150, "y": 300}

3. "type" - Types text into the currently focused field. Provide "text".
   Example: {"action": "type", "text": "hello world"}

4. "press_key" - Presses a single key. Provide "key".
   Supported keys: enter, tab, space, esc, up, down, left, right, backspace, f1-f12
   Example: {"action": "press_key", "key": "enter"}

5. "shortcut" - Presses a keyboard shortcut. Provide "modifiers" array and "key".
   Example: {"action": "shortcut", "modifiers": ["cmd"], "key": "space"}
   Example: {"action": "shortcut", "modifiers": ["cmd"], "key": "c"}

6. "scroll" - Scrolls inside a node. Provide "direction" ("up" or "down") and "amount".
   Example: {"action": "scroll", "direction": "down", "amount": 10}

7. "terminal" - Executes a shell command in the background. Provide "command".
   Example: {"action": "terminal", "command": "ls -la"}

8. "done" - If the current step is fully completed. Provide "message".
   Example: {"action": "done", "message": "Clicked the button successfully"}

IMPORTANT RULES:
- ALWAYS prefer "click" (by node_id) over "click_xy". Only use "click_xy" as a last resort when the element is invisible to the OS tree.
- STRICT VERB MATCHING: If the task says "Type [text]", you MUST return a "type" action. Do NOT return a "click" action. Assume the field is already focused.
- To open Spotlight search on macOS: {"action": "shortcut", "modifiers": ["cmd"], "key": "space"}
- After typing in Spotlight, press Enter to launch the app: {"action": "press_key", "key": "enter"}
- Match nodes by their "title", "description", "xpath", or "spatial_context" field to find the right element.

ROBUSTNESS RULES:
- If the current step says to "type" something, you MUST use the "type" action. Do NOT use "click" to focus it again if a previous step already focused it.
- If the current step says to "press" a key or shortcut, use "press_key" or "shortcut".
- Respond with ONLY ONE action as valid JSON. No extra text.
"""

def run_executor(pruned_nodes: List[UniversalNode], task: str, app_name: str = "", custom_instructions: str = "", kb_context: str = "") -> Dict[str, Any]:
    """
    Takes the pruned nodes and the task, asks the Executor LLM for the next action,
    and returns the action dict.
    """
    node_list = [n.to_llm_dict() for n in pruned_nodes]
    ui_map = json.dumps(node_list, indent=2)
    
    history_data = ""
    if app_name:
        history_list = get_history(app_name)
        if history_list:
            history_data = json.dumps(history_list[-5:], indent=2) # Get last 5 tasks
            
    history_section = f"\n\nPAST TASK HISTORY:\n{history_data}" if history_data else ""
    custom_section = f"\n\nCUSTOM INSTRUCTIONS:\n{custom_instructions}" if custom_instructions else ""
    kb_section = f"\n\nKNOWLEDGE BASE CONTEXT:\n{kb_context}" if kb_context else ""
    
    user_prompt = f"TASK: {task}{custom_section}{kb_section}{history_section}\n\nPRUNED UI MAP:\n{ui_map}\n\nWhat is the next action?"
    
    try:
        response = call_openrouter(EXECUTOR_PROMPT, user_prompt, json_mode=True)
        data = json.loads(response)
        return data
    except Exception as e:
        print(f"Executor Error: {e}")
        return {"action": "error", "message": str(e)}


BATCH_EXECUTOR_PROMPT = """
You are the Batch Executor Agent of an AgentOS Middleware Daemon.
You will receive a list of highly actionable Universal Nodes and a list of STEPS representing an OVERALL TASK.
Your goal is to map EVERY step in the list to its corresponding physical action.

IMPORTANT: If 'CUSTOM INSTRUCTIONS' or 'KNOWLEDGE BASE CONTEXT' are provided, you MUST strictly adhere to them.

You will also receive past successful task history. Use it to learn how similar tasks were solved.

Allowed Actions (same as single executor):
1. "click" - Provide "node_id". Match by "title" or "description" field.
2. "type" - Provide "text".
3. "press_key" - Provide "key" (enter, tab, space, esc, up, down, left, right, backspace, f1-f12).
4. "shortcut" - Provide "modifiers" array and "key".
5. "scroll" - Provide "direction" and "amount".
6. "terminal" - Provide "command".

IMPORTANT: Match nodes by their "description" or "title" field to find the correct element.

Respond ONLY in this JSON format:
{
  "actions": [
    {"action": "click", "node_id": "14", "step": "Click the 7 button"},
    {"action": "click", "node_id": "25", "step": "Click the plus button"},
    {"action": "click", "node_id": "24", "step": "Click the 3 button"},
    {"action": "click", "node_id": "28", "step": "Click the equals button"}
  ],
  "can_batch": true
}

If the steps are complex (e.g., the UI will change significantly between steps, like navigating to a new page), set "can_batch" to false and return only the first action.
"""


def run_batch_executor(pruned_nodes: List[UniversalNode], steps: List[str], task: str, app_name: str = "", custom_instructions: str = "", kb_context: str = "") -> Dict[str, Any]:
    """
    Takes the pruned nodes and ALL steps, asks the Executor LLM for ALL actions at once.
    Returns a dict with "actions" list and "can_batch" flag.
    """
    node_list = [n.to_llm_dict() for n in pruned_nodes]
    ui_map = json.dumps(node_list, indent=2)

    history_data = ""
    if app_name:
        history_list = get_history(app_name)
        if history_list:
            history_data = json.dumps(history_list[-5:], indent=2)

    history_section = f"\n\nPAST TASK HISTORY:\n{history_data}" if history_data else ""
    custom_section = f"\n\nCUSTOM INSTRUCTIONS:\n{custom_instructions}" if custom_instructions else ""
    kb_section = f"\n\nKNOWLEDGE BASE CONTEXT:\n{kb_context}" if kb_context else ""

    steps_text = "\n".join([f"  {i+1}. {s}" for i, s in enumerate(steps)])
    user_prompt = f"OVERALL TASK: {task}{custom_section}{kb_section}{history_section}\n\nSTEPS TO EXECUTE:\n{steps_text}\n\nUI MAP:\n{ui_map}\n\nReturn ALL actions for ALL steps."

    try:
        response = call_openrouter(BATCH_EXECUTOR_PROMPT, user_prompt, json_mode=True)
        data = json.loads(response)
        return data
    except Exception as e:
        print(f"Batch Executor Error: {e}")
        return {"actions": [], "can_batch": False}

