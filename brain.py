import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = "deepseek/deepseek-v4-flash"

# We can also use Groq if OPENROUTER_API_KEY is not set
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

SYSTEM_PROMPT = """You are Jarvis, a desktop AI assistant controlling a Mac.
You receive a TASK PROGRESS report showing which step you are on and what you need to do next.
You also receive the current UI tree (Accessibility Node Tree) of the active window.

Your job: Execute ONLY the current step described in the progress report.

CRITICAL RULES:
1. To SCROLL through a list, ALWAYS use the "scroll" action. NEVER use arrow keys to scroll lists.
2. Before scrolling, CLICK on the list area first so the mouse is positioned over it.
3. Return a JSON with an "actions" array. Batch as many actions as you are confident will complete the CURRENT STEP.
4. DO NOT skip ahead to future steps. Only do what the current step says.
5. To open an app: shortcut cmd+space → type app name → press enter.
6. Look for list nodes (AXList, AXScrollArea, AXTable) for scrolling. Do NOT click search bars or toolbar buttons when you need to scroll.
7. Each scroll amount of 5 ≈ 1 contact/item. To scroll past 10 contacts, use amount=50.

Allowed Actions:
- {"action": "type", "text": "Hello"}
- {"action": "press_key", "key": "enter"} (keys: enter, tab, space, esc)
- {"action": "shortcut", "modifiers": ["cmd"], "key": "space"}
- {"action": "click", "node_id": 12}
- {"action": "scroll", "direction": "down", "amount": 30}
- {"action": "step_done"} (Use this ONLY when the current step is fully complete)

Return ONLY valid JSON.
"""

def decide_next_action(step_context, ui_tree_json):
    """Sends the step context and UI tree to decide actions for the current step."""
    
    prompt = f"{step_context}\n\nCurrent UI Tree:\n{ui_tree_json}\n\nWhat actions should you take to complete the CURRENT STEP?"
    
    # Try OpenRouter first
    if OPENROUTER_API_KEY:
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://localhost:8080",
            "X-Title": "Jarvis Native",
        }
        data = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"}
        }
        try:
            response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=10)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            print(f"OpenRouter Error: {e}")
            
    # Fallback to Groq
    if GROQ_API_KEY:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "llama-3.1-8b-instant",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"}
        }
        try:
            response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=data, timeout=10)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            print(f"Groq Error: {e}")
            
    return {"action": "speak", "text": "API connection failed."}

if __name__ == "__main__":
    # Test Brain
    print(decide_next_action("Open spotlight", "{}"))
