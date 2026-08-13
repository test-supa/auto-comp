import time
import json
import logging
from node_extractor import get_ui_tree
from brain import decide_next_action
from executor import execute_action
from voice import record_audio, transcribe_audio_groq, speak_text_sync
from task_manager import TaskManager

logging.basicConfig(level=logging.INFO)

def start_voice_loop():
    task_mgr = TaskManager()
    logging.info("Starting Jarvis Voice Loop. Press Ctrl+C to exit.")
    speak_text_sync("Jarvis is online.")
    
    # Show memory summary on startup
    print(task_mgr.get_memory_summary())
    
    while True:
        try:
            # 1. Listen for user command
            print("\n" + "="*50)
            user_input = input("Press ENTER to speak (or type 'quit' to exit): ")
            if user_input.lower() == 'quit':
                break
                
            audio_io = record_audio(duration=15)
            command_text = transcribe_audio_groq(audio_io)
            
            if not command_text.strip():
                print("Could not hear anything.")
                continue
                
            print(f"You: {command_text}")
            
            # 2. Plan the task into steps
            print("\n🧠 Planning task...")
            steps = task_mgr.plan_task(command_text)
            
            if not steps:
                speak_text_sync("I could not plan that task. Please try again.")
                continue
            
            speak_text_sync(f"I have a plan with {len(steps)} steps. Starting now.")
            
            # 3. Execute step by step
            max_retries_per_step = 3
            
            while not task_mgr.is_task_complete():
                current_step = task_mgr.get_current_step()
                print(f"\n▶️  Executing Step {current_step['step']}: {current_step['description']}")
                
                retries = 0
                step_complete = False
                
                while not step_complete and retries < max_retries_per_step:
                    # Get fresh UI tree
                    ui_tree_json = get_ui_tree()
                    ui_tree = json.loads(ui_tree_json)
                    
                    if "error" in ui_tree:
                        print(f"   Waiting for window... ({ui_tree['error']})")
                        time.sleep(2)
                        retries += 1
                        continue
                    
                    # Get step context and ask brain for actions
                    step_context = task_mgr.get_step_context()
                    response_json = decide_next_action(step_context, ui_tree_json)
                    
                    # Parse actions
                    if "actions" in response_json:
                        actions = response_json["actions"]
                    else:
                        actions = [response_json]
                    
                    print(f"   Executing {len(actions)} actions...")
                    
                    # Execute all actions
                    executed_actions = []
                    for action in actions:
                        if action.get("action") == "step_done":
                            step_complete = True
                            break
                        else:
                            print(f"   → {action}")
                            execute_action(action, ui_tree)
                            executed_actions.append(action)
                            time.sleep(0.5)
                    
                    task_mgr.log_actions(executed_actions)
                    
                    if not step_complete:
                        # Wait for UI to update then verify
                        time.sleep(2)
                        verify_ui = get_ui_tree()
                        verified = task_mgr.verify_step(verify_ui)
                        
                        if verified:
                            step_complete = True
                        else:
                            retries += 1
                            print(f"   ⚠️  Step not verified. Retrying ({retries}/{max_retries_per_step})...")
                
                if step_complete:
                    task_mgr.advance_step()
                else:
                    print(f"   ❌ Step failed after {max_retries_per_step} retries. Moving on...")
                    task_mgr.advance_step()  # Move on to avoid getting stuck
            
            # 4. Task complete!
            task_mgr.complete_task(success=True)
            speak_text_sync("Task completed successfully!")
            print("\n🎉 Task completed!")
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            logging.error(f"Error in main loop: {e}")
            
if __name__ == "__main__":
    start_voice_loop()
