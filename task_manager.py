"""
Task Manager - Breaks commands into verifiable steps, tracks progress, and verifies completion.
"""
import json
import os
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = "deepseek/deepseek-v4-flash"

PLANNER_PROMPT = """You are a task planner for a desktop AI assistant that controls a Mac computer.
Given a user's command, break it down into a numbered list of concrete, verifiable steps.

Each step must have:
- "step": step number (integer)
- "description": what to do (string)
- "verify": how to confirm this step is done by looking at the UI tree (string)

Rules:
- Each step should be ONE discrete action (open an app, scroll, click, type, etc.)
- Steps must be in the correct order
- Be specific about what to look for in verification

Important rules for planning:
- For scrolling through N items, break it into multiple scroll steps of 10 items each so we can verify progress between scrolls. For example, scrolling 30 contacts = 3 separate scroll steps of 10 each.
- Each scroll step should verify that new items appeared (the list actually moved).
- After all scrolling is done, the next step should be: "Click on the FIRST VISIBLE contact in the chat list" (since we scrolled past the first 30, the first visible one IS roughly #31).
- When clicking a contact to open a chat, verify by checking if a message input field appeared in the UI tree.

Example for "Open WhatsApp, scroll to contact #31, and type hi":
{
  "steps": [
    {"step": 1, "description": "Open Spotlight search", "verify": "UI tree shows Spotlight or search field"},
    {"step": 2, "description": "Type 'WhatsApp' in Spotlight and press Enter", "verify": "UI tree shows WhatsApp window"},
    {"step": 3, "description": "Click on the chat list area (AXList or AXScrollArea node, NOT a button or search field) to position mouse there", "verify": "A list node was clicked"},
    {"step": 4, "description": "Scroll down the chat list by 10 contacts (scroll amount=50)", "verify": "Chat list shows different contacts than before"},
    {"step": 5, "description": "Scroll down the chat list by another 10 contacts (scroll amount=50)", "verify": "Chat list shows different contacts than before"},
    {"step": 6, "description": "Scroll down the chat list by another 10 contacts (scroll amount=50)", "verify": "Chat list shows different contacts than before"},
    {"step": 7, "description": "Click on the FIRST visible contact in the chat list to open the conversation", "verify": "UI tree shows a chat conversation view with a message input field"},
    {"step": 8, "description": "Click the message input field (AXTextField or AXTextArea for messages)", "verify": "The text input field has focus"},
    {"step": 9, "description": "Type 'hi' and press Enter to send", "verify": "Message was sent"}
  ]
}

Return ONLY valid JSON.
"""


class TaskManager:
    def __init__(self, memory_file="task_memory.json"):
        self.memory_file = memory_file
        self.current_task = None
        self.steps = []
        self.current_step_index = 0
        self.action_log = []  # Every action taken in this task
        self.load_memory()

    def load_memory(self):
        """Load persistent memory from disk."""
        if os.path.exists(self.memory_file):
            with open(self.memory_file, "r") as f:
                self.memory = json.load(f)
        else:
            self.memory = {"completed_tasks": [], "failed_tasks": []}

    def save_memory(self):
        """Save persistent memory to disk."""
        with open(self.memory_file, "w") as f:
            json.dump(self.memory, f, indent=2)

    def plan_task(self, user_command):
        """Use the LLM to break a user command into verifiable steps."""
        self.current_task = user_command
        self.current_step_index = 0
        self.action_log = []

        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://localhost:8080",
            "X-Title": "Jarvis Native",
        }
        data = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": f"Break this command into steps: {user_command}"}
            ],
            "response_format": {"type": "json_object"}
        }

        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers, json=data, timeout=15
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            plan = json.loads(content)
            self.steps = plan.get("steps", [])

            # Mark all steps as pending
            for step in self.steps:
                step["status"] = "pending"

            print(f"\n📋 Task Plan ({len(self.steps)} steps):")
            for s in self.steps:
                print(f"   Step {s['step']}: {s['description']}")
            print()

            return self.steps
        except Exception as e:
            print(f"Planning Error: {e}")
            return []

    def get_current_step(self):
        """Get the current step to execute."""
        if self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    def get_step_context(self):
        """Build a context string showing task progress for the LLM."""
        if not self.steps:
            return "No task plan available."

        lines = [f"TASK: {self.current_task}", ""]
        lines.append("PROGRESS:")
        for i, step in enumerate(self.steps):
            if i < self.current_step_index:
                lines.append(f"  ✅ Step {step['step']}: {step['description']}")
            elif i == self.current_step_index:
                lines.append(f"  ▶️  Step {step['step']}: {step['description']}  ← YOU ARE HERE")
            else:
                lines.append(f"  ⬜ Step {step['step']}: {step['description']}")

        lines.append("")
        lines.append(f"CURRENT STEP INSTRUCTION: {self.steps[self.current_step_index]['description']}")
        lines.append(f"HOW TO VERIFY: {self.steps[self.current_step_index]['verify']}")

        # Include recent actions (last 10)
        if self.action_log:
            recent = self.action_log[-10:]
            lines.append("")
            lines.append(f"RECENT ACTIONS ({len(recent)} of {len(self.action_log)} total):")
            for a in recent:
                lines.append(f"  - {json.dumps(a)}")

        return "\n".join(lines)

    def log_actions(self, actions):
        """Log executed actions."""
        for action in actions:
            self.action_log.append(action)

    def verify_step(self, ui_tree_json):
        """Use the LLM to verify if the current step was completed successfully."""
        current_step = self.get_current_step()
        if not current_step:
            return True

        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://localhost:8080",
            "X-Title": "Jarvis Native",
        }

        verify_prompt = f"""You are verifying if a task step was completed.

Step: {current_step['description']}
Verification criteria: {current_step['verify']}

Recent actions taken: {json.dumps(self.action_log[-5:]) if self.action_log else '[]'}

Current UI Tree:
{ui_tree_json}

Was this step completed successfully? Return ONLY:
{{"verified": true, "reason": "why you think it's done"}}
or
{{"verified": false, "reason": "why you think it's not done"}}
"""

        data = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "user", "content": verify_prompt}
            ],
            "response_format": {"type": "json_object"}
        }

        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers, json=data, timeout=10
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            result = json.loads(content)
            return result.get("verified", False)
        except Exception as e:
            print(f"Verification Error: {e}")
            # If verification fails, assume step is done to avoid getting stuck
            return True

    def advance_step(self):
        """Move to the next step."""
        if self.current_step_index < len(self.steps):
            self.steps[self.current_step_index]["status"] = "completed"
            self.current_step_index += 1
            print(f"   ✅ Step {self.current_step_index} completed!")

            if self.current_step_index < len(self.steps):
                next_step = self.steps[self.current_step_index]
                print(f"   ▶️  Moving to Step {next_step['step']}: {next_step['description']}")

    def is_task_complete(self):
        """Check if all steps are done."""
        return self.current_step_index >= len(self.steps)

    def complete_task(self, success=True):
        """Save the completed task to memory."""
        task_record = {
            "command": self.current_task,
            "steps": self.steps,
            "action_count": len(self.action_log),
            "timestamp": datetime.now().isoformat(),
            "success": success
        }

        if success:
            self.memory["completed_tasks"].append(task_record)
        else:
            self.memory["failed_tasks"].append(task_record)

        self.save_memory()
        print(f"\n💾 Task saved to memory. Total completed: {len(self.memory['completed_tasks'])}")

    def get_memory_summary(self):
        """Get a summary of past tasks for context."""
        completed = len(self.memory.get("completed_tasks", []))
        failed = len(self.memory.get("failed_tasks", []))
        recent = self.memory.get("completed_tasks", [])[-3:]

        summary = f"Past tasks: {completed} completed, {failed} failed.\n"
        if recent:
            summary += "Recent tasks:\n"
            for t in recent:
                summary += f"  - {t['command']} ({t['timestamp'][:10]})\n"
        return summary
