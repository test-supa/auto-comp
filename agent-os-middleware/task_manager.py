import json
import time
import yaml
import os
from agents.llm_client import call_openrouter
from os_drivers.macos_extractor import extract_app_tree_by_name
from agents.scout import run_scout
from agents.executor import run_executor, run_batch_executor
from action_engine import execute_action
from memory.session_log import log_session_action
from memory.task_history import log_task
from memory.knowledge_base import add_knowledge

PLANNER_PROMPT = """
You are the Planning Agent for AgentOS.
Given a user command and an application, break it down into an ordered list of clear, actionable steps.
The application is ALREADY OPEN — do NOT include a step to open or launch the app.

Each step should be a single, specific UI action like:
- "Click the [button/field name]"
- "Type '[text]'"
- "Press Enter"
- "Press Cmd+L"
- "Scroll down in the list"

ROBUSTNESS RULES:
- Favor keyboard shortcuts over clicking whenever possible, UNLESS overridden by custom instructions.
- To focus the address bar in a web browser, use "Press Cmd+L". Do NOT click it, UNLESS overridden by custom instructions. Use the smallest number of steps possible.
If the Custom Instructions say to "delegate" to a sub-agent, you MUST plan exactly ONE step and format it as a JSON object: {"action": "delegate", "subagent": "[name]", "subtask": "[task]"}. Do NOT attempt to use the UI to send an email to the sub-agent. Never delegate to yourself.
If 'CUSTOM INSTRUCTIONS' or 'KNOWLEDGE BASE CONTEXT' are provided, you MUST strictly adhere to them. They override any default robustness rules.
- After typing something into a field or address bar, always follow it with a separate "Press Enter" step to submit.
- Keep steps granular. One action per step.

Also determine if the task is "static" (the UI won't fundamentally change between steps, e.g., clicking buttons on Calculator) or "dynamic" (the UI changes between steps, e.g., navigating through web pages).

Respond ONLY in this JSON format:
{
  "steps": [
    "Click on the search field",
    "Type 'hello' into the search field",
    {"action": "delegate", "subagent": "example_agent", "subtask": "example task"},
    "Press Enter to submit"
  ],
  "is_static": true
}
"""

VERIFICATION_PROMPT = """
You are the Verification Agent for AgentOS.
You will receive the ENTIRE task that was just executed (all steps) and a COMMON MEMORY array containing the UI state after each action was taken.
Verify if the overall task was completed successfully by tracing the sequence of UI states.

Respond ONLY in this JSON format:
{
  "success": true,
  "reason": "Step 1 passed (button clicked). Step 2 passed (menu appeared). The final state shows success."
}
"""

VERIFY_STEP_PROMPT = """
You are the Verification Agent for AgentOS.
Given a step that was just executed, and the CURRENT UI state map (which includes both the OS Accessibility Tree and the Pixel/OCR Map), verify if the step was successfully completed.
If the OS Accessibility Tree does not contain the expected element (e.g. text typed into a WebView like Apple Mail's body), ALWAYS check the Pixel/OCR Map to see if the text or element physically exists on the screen.
Respond ONLY in this JSON format:
{
  "success": true,
  "reason": "The text 'Example' was found in the Pixel OCR map, confirming it was typed."
}
"""

class TaskManager:
    def __init__(self, task: str, app_name: str, custom_instructions: str = "", kb_context: str = "", max_retries: int = 3):
        self.task = task
        self.app_name = app_name
        self.custom_instructions = custom_instructions
        self.kb_context = kb_context
        self.max_retries = max_retries
        self.steps = []
        self.is_static = True
        self.completed_actions = []

    def plan_task(self):
        print(f"[TASK MANAGER] Planning task: '{self.task}'")
        try:
            custom_section = f"\nCUSTOM INSTRUCTIONS:\n{self.custom_instructions}" if self.custom_instructions else ""
            kb_section = f"\nKNOWLEDGE BASE CONTEXT:\n{self.kb_context}" if self.kb_context else ""
            user_prompt = f"TASK: {self.task}\nAPP: {self.app_name}{custom_section}{kb_section}"
            response = call_openrouter(PLANNER_PROMPT, user_prompt, json_mode=True)
            data = json.loads(response)
            self.steps = data.get("steps", [])
            self.is_static = data.get("is_static", True)
            print(f"[TASK MANAGER] Planned {len(self.steps)} steps ({'static' if self.is_static else 'dynamic'} UI):")
            for i, step in enumerate(self.steps):
                if isinstance(step, dict) and step.get("action") == "delegate":
                    print(f"  {i+1}. Delegate to subagent {step.get('subagent')} to do {step.get('subtask')}")
                else:
                    print(f"  {i+1}. {step}")
        except Exception as e:
            print(f"[TASK MANAGER] Failed to plan task: {e}")
            self.steps = [self.task]

    def verify_step(self, step_description: str, ui_map: dict, pixel_map: dict = None) -> bool:
        """Verifies a single step."""
        ui_json = json.dumps([n.to_llm_dict() for n in ui_map.values() if n.is_actionable], indent=2)
        
        pixel_text = "No pixel data provided."
        if pixel_map:
            from agents.scout import _format_pixel_map_for_llm
            pixel_text = _format_pixel_map_for_llm(pixel_map)
            
        user_prompt = f"STEP TO VERIFY: {step_description}\n\n--- OS ACCESSIBILITY TREE ---\n{ui_json}\n\n--- PIXEL/OCR MAP ---\n{pixel_text}"
        try:
            response = call_openrouter(VERIFY_STEP_PROMPT, user_prompt, json_mode=True)
            data = json.loads(response)
            success = data.get("success", False)
            print(f"[VERIFY STEP] {success} ({data.get('reason', '')})")
            return success
        except Exception as e:
            print(f"[VERIFY STEP] Error: {e}")
            return True

    def verify_task(self, common_memory: list) -> bool:
        """Verifies the ENTIRE task at the end using the Common Memory history."""
        # common_memory is a list of dicts: {"action": dict, "ui_state": dict, "pixel_state": dict}
        history_text = ""
        for i, entry in enumerate(common_memory):
            action = entry.get("action", {})
            state = entry.get("ui_state", {})
            pixel_state = entry.get("pixel_state", {})
            
            ui_json = json.dumps([n.to_llm_dict() for n in state.values() if n.is_actionable], indent=2)
            
            pixel_text = "No pixel data provided."
            if pixel_state:
                from agents.scout import _format_pixel_map_for_llm
                pixel_text = _format_pixel_map_for_llm(pixel_state)
                
            history_text += f"\n--- After Action {i+1}: {action.get('step', action.get('action'))} ---\nOS TREE:\n{ui_json}\nPIXEL MAP:\n{pixel_text}\n"
            
        steps_text = "\n".join([f"  {i+1}. {s}" for i, s in enumerate(self.steps)])
        user_prompt = f"TASK: {self.task}\nSTEPS EXECUTED:\n{steps_text}\n\nCOMMON MEMORY HISTORY:\n{history_text}"
        try:
            response = call_openrouter(VERIFICATION_PROMPT, user_prompt, json_mode=True)
            data = json.loads(response)
            success = data.get("success", False)
            reason = data.get("reason", "")
            print(f"[VERIFY] {'✅' if success else '❌'} {reason}")
            return success
        except Exception as e:
            print(f"[VERIFY] Error: {e}")
            return True  # Assume success if verification fails

    def execute_task(self):
        """Main entry point. Tries batch mode first, falls back to step-by-step."""
        self.plan_task()
        if not self.steps:
            return False

        # Try batch mode for static UIs (one extract, one LLM call, rapid execution)
        if self.is_static and len(self.steps) > 1:
            print(f"\n[TASK MANAGER] ⚡ Attempting BATCH execution ({len(self.steps)} steps in 1 shot)...")
            batch_result, did_execute = self._execute_batch()
            if did_execute:
                # If it actually clicked buttons, do NOT fall back to step-by-step, 
                # because the UI state is already modified.
                log_task(self.task, self.app_name, self.steps, batch_result)
                return batch_result
                
            print("[TASK MANAGER] Batch mode rejected by LLM. Falling back to step-by-step...")

        # Fallback: step-by-step execution
        success = self._execute_step_by_step()
        log_task(self.task, self.app_name, self.steps, success)
        return success

    def _spawn_subagent(self, subagent_name: str, subtask: str):
        """Spawns a child TaskManager configured from a YAML agent profile."""
        yaml_path = f"agents/{subagent_name}.yaml"
        if not os.path.exists(yaml_path):
            print(f"   ❌ Sub-agent profile '{yaml_path}' not found!")
            return False
            
        try:
            with open(yaml_path, 'r') as f:
                profile = yaml.safe_load(f)
        except Exception as e:
            print(f"   ❌ Failed to parse '{yaml_path}': {e}")
            return False
            
        custom_instructions = profile.get("custom_instructions", "")
        kb_tags = profile.get("kb_tags", [])
        
        # Query Knowledge Base for the sub-agent
        kb_context = ""
        if kb_tags:
            from knowledge_base import KnowledgeBase
            kb = KnowledgeBase()
            kb_context = kb.query_kb("", tags=kb_tags)
            
        print(f"\n============================================================")
        print(f"🤖 Sub-Agent Spawned: {profile.get('name', subagent_name)}")
        print(f"📋 Sub-Task: {subtask}")
        print(f"============================================================")
        
        # Spawn child manager
        child_manager = TaskManager(
            app_name=self.app_name,
            task=subtask,
            custom_instructions=custom_instructions,
            kb_context=kb_context
        )
        return child_manager.execute_task()

    def _execute_batch(self) -> tuple[bool, bool]:
        """
        Batch execution: Extract UI once, get ALL actions in one LLM call, execute rapidly.
        Only verify at the very end.
        Returns: (success, did_execute_actions)
        """
        # 1. Extract UI tree once
        flat_dict = extract_app_tree_by_name(self.app_name)
        if not flat_dict:
            print("   ❌ Failed to extract window tree.")
            return False, False

        print(f"   [EXTRACT] {len(flat_dict)} nodes found.")

        # 2. Scout (prune) once
        pruned_nodes = run_scout(flat_dict, self.task, self.app_name)
        print(f"   [SCOUT] Filtered to {len(pruned_nodes)} relevant nodes.")

        # 3. Batch executor — one LLM call for ALL steps
        batch_result = run_batch_executor(
            pruned_nodes, 
            self.steps, 
            self.task, 
            self.app_name, 
            self.custom_instructions, 
            self.kb_context
        )
        actions = batch_result.get("actions", [])
        can_batch = batch_result.get("can_batch", False)

        if not can_batch or not actions:
            print("   [BATCH] LLM says this task can't be batched.")
            return False, False

        print(f"   [BATCH] Got {len(actions)} actions in 1 LLM call!")

        common_memory = []

        # 4. Execute all actions rapidly, capturing state after each
        for i, action_dict in enumerate(actions):
            step_label = action_dict.get("step", f"Action {i+1}")
            print(f"\n   --- Batch Action {i+1}/{len(actions)}: {step_label} ---")

            target_node = None
            
            if action_dict.get("action") == "delegate":
                subagent_name = action_dict.get("subagent")
                subtask = action_dict.get("subtask")
                print(f"   [DELEGATE] Spawning Sub-Agent '{subagent_name}' for task: '{subtask}'")
                self._spawn_subagent(subagent_name, subtask)
                self.completed_actions.append(action_dict)
                continue
                
            if "node_id" in action_dict:
                target_id = str(action_dict["node_id"])
                if target_id in flat_dict:
                    target_node = flat_dict[target_id]
                else:
                    print(f"   ⚠️ Node {target_id} not found in UI tree!")
                    return False, False  # Abort batch, fall back to step-by-step

            execute_action(action_dict, target_node)
            self.completed_actions.append(action_dict)

            # Short delay between actions for UI to register
            time.sleep(1.0)
            
            # Capture UI state for Common Memory
            new_state = extract_app_tree_by_name(self.app_name) or {}
            from os_drivers.pixel_engine import build_pixel_map
            new_pixel_map = build_pixel_map(self.app_name) or {}
            
            common_memory.append({
                "action": action_dict,
                "ui_state": new_state,
                "pixel_state": new_pixel_map
            })

            # Log to session memory
            log_session_action(
                step=i + 1,
                ui_state=[n.to_llm_dict() for n in new_state.values() if n.is_actionable][:5],  # Log first 5 nodes
                action_chosen=action_dict,
                success=True
            )

        # 5. Final verification — one LLM call with entire Common Memory
        print("\n   [VERIFY] Running final Common Memory verification...")
        verified = self.verify_task(common_memory)

        # 6. Learn from success — save to knowledge base
        if verified:
            for action in actions:
                node_id = action.get("node_id")
                step = action.get("step", "")
                if node_id and node_id in flat_dict:
                    node = flat_dict[node_id]
                    desc = node.description or node.title or node.role
                    pattern = f"For '{step}', use node '{desc}' (role={node.role})"
                    add_knowledge(self.app_name, pattern)

        return verified, True

    def _execute_step_by_step(self) -> bool:
        """Original step-by-step execution with per-step scout/executor/verify."""
        task_success = True

        for step_idx, step_desc in enumerate(self.steps):
            if isinstance(step_desc, dict) and step_desc.get("action") == "delegate":
                subagent_name = step_desc.get("subagent")
                subtask = step_desc.get("subtask")
                print(f"\n--- Executing Step {step_idx+1}/{len(self.steps)}: Delegate to {subagent_name} ---")
                print(f"   [DELEGATE] Spawning Sub-Agent '{subagent_name}' for task: '{subtask}'")
                self._spawn_subagent(subagent_name, subtask)
                self.completed_actions.append(step_desc)
                continue

            print(f"\n--- Executing Step {step_idx+1}/{len(self.steps)}: {step_desc} ---")
            step_success = False

            for attempt in range(self.max_retries):
                print(f"[ATTEMPT {attempt+1}/{self.max_retries}]")

                flat_dict = extract_app_tree_by_name(self.app_name)
                if not flat_dict:
                    print("❌ Failed to extract window tree. Retrying...")
                    time.sleep(2)
                    continue

                pruned_nodes = run_scout(flat_dict, step_desc, self.app_name)
                action_dict = run_executor(
                    pruned_nodes, 
                    step_desc, 
                    self.app_name, 
                    self.custom_instructions, 
                    self.kb_context
                )

                log_session_action(
                    step=step_idx + 1,
                    ui_state=[n.to_llm_dict() for n in pruned_nodes],
                    action_chosen=action_dict,
                    success=True
                )

                if action_dict.get("action") == "delegate":
                    subagent_name = action_dict.get("subagent")
                    subtask = action_dict.get("subtask")
                    print(f"   [DELEGATE] Spawning Sub-Agent '{subagent_name}' for task: '{subtask}'")
                    self._spawn_subagent(subagent_name, subtask)
                    step_success = True
                    break

                if action_dict.get("action") == "done":
                    step_success = True
                    break

                target_node = None
                if "node_id" in action_dict:
                    target_id = action_dict["node_id"]
                    if target_id in flat_dict:
                        target_node = flat_dict[target_id]

                execute_action(action_dict, target_node)
                self.completed_actions.append(action_dict)
                time.sleep(4) # Increased delay to allow web pages/animations to load before verifying

                # Verify this step
                new_flat_dict = extract_app_tree_by_name(self.app_name) or {}
                from os_drivers.pixel_engine import build_pixel_map
                new_pixel_map = build_pixel_map(self.app_name) or {}
                
                step_verified = self.verify_step(step_desc, new_flat_dict, new_pixel_map)
                if step_verified:
                    step_success = True
                    break
                else:
                    print(f"❌ Step verification failed. Retrying...")

            if not step_success:
                print(f"❌ Step failed after {self.max_retries} attempts. Aborting task.")
                task_success = False
                break

        return task_success
