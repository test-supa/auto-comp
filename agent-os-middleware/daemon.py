import time
import subprocess
import sys
from task_manager import TaskManager
from voice import speak, listen_and_transcribe


def launch_app(app_name: str) -> bool:
    """Launches an app using macOS `open -a` command. Fast and reliable."""
    try:
        result = subprocess.run(["open", "-a", app_name], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print(f"   ✅ Launched '{app_name}' via system command.")
            time.sleep(2)
            return True
        else:
            print(f"   ⚠️  Could not launch '{app_name}' directly.")
            return False
    except Exception as e:
        print(f"   ⚠️  Launch error: {e}")
        return False


def start_daemon(task: str, app_name: str, custom_instructions: str = "", kb_context: str = ""):
    print(f"============================================================")
    print(f"🤖 AgentOS Middleware Daemon")
    print(f"📋 Goal: {task}")
    print(f"🎯 Target App: {app_name}")
    print(f"============================================================\n")

    # 1. Bring app to foreground
    success = launch_app(app_name)
    if not success:
        print(f"⚠️ Could not automatically launch/focus '{app_name}'. Continuing anyway...")
    else:
        print(f"   ✅ Launched '{app_name}' via system command.")

    time.sleep(2)  # Give app time to render

    # 2. Hand off to Task Manager
    manager = TaskManager(task, app_name, custom_instructions, kb_context)
    success = manager.execute_task()

    if success:
        print("\n✅ Task completed successfully!")
        speak("Task completed successfully.")
    else:
        print("\n❌ Task failed to complete.")
        speak("Sorry, the task failed.")

    return success


def parse_command(user_input: str):
    """
    Parses user input into (app_name, task).
    Supports formats:
      - "Calculator: click the 5 button"
      - "open Calculator and click the 5 button"
    """
    user_input = user_input.strip()

    if ":" in user_input:
        parts = user_input.split(":", 1)
        return parts[0].strip(), parts[1].strip()

    # Try "open [App] and [task]"
    lower = user_input.lower()
    if lower.startswith("open ") and " and " in lower:
        rest = user_input[5:]  # Remove "open "
        idx = rest.lower().index(" and ")
        app_name = rest[:idx].strip()
        task = rest[idx+5:].strip()
        return app_name, task

    return None, user_input


def interactive_loop():
    """Text-based interactive command loop."""
    print("\n" + "="*60)
    print("🤖 AgentOS Middleware — Interactive Mode (Text)")
    print("="*60)
    print("Type your command in the format: [app_name]: [task]")
    print("Or: open [app] and [do something]")
    print("Examples:")
    print("  Calculator: Click the number 5")
    print("  open Safari and go to google.com")
    print("Type 'quit' to exit, 'voice' to switch to voice mode.\n")

    task_count = 0
    while True:
        try:
            user_input = input("🎯 Command: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("👋 Goodbye!")
            break
        if user_input.lower() == "voice":
            voice_loop()
            return

        app_name, task = parse_command(user_input)
        if not app_name:
            app_name = input("   Which app? ").strip()
        if not app_name or not task:
            print("   ⚠️  Please provide both an app name and a task.")
            continue

        task_count += 1
        print(f"\n--- Task #{task_count} ---")
        start_daemon(task, app_name)
        print()


def voice_loop():
    """Voice-based interactive loop. Speak commands, hear results."""
    print("\n" + "="*60)
    print("🤖 AgentOS Middleware — Voice Mode 🎤")
    print("="*60)
    print("Say your command in the format: '[App name]: [task]'")
    print("Or: 'open [app] and [do something]'")
    print("Say 'quit' or 'exit' to stop. Press Ctrl+C to abort.\n")

    speak("Agent OS voice mode activated. What would you like me to do?")

    task_count = 0
    while True:
        try:
            print("\n🎤 Press Enter to speak (or type 'text' to switch to text mode)...")
            trigger = input().strip()
            if trigger.lower() == "text":
                interactive_loop()
                return
            if trigger.lower() in ("quit", "exit", "q"):
                speak("Goodbye!")
                break

            # Record and transcribe
            text = listen_and_transcribe(duration=6)
            if not text:
                print("   Didn't catch that. Try again.")
                speak("I didn't catch that. Please try again.")
                continue

            print(f"   📝 You said: '{text}'")

            # Check for exit commands
            if text.lower().strip() in ("quit", "exit", "stop", "goodbye"):
                speak("Goodbye!")
                break

            app_name, task = parse_command(text)
            if not app_name:
                speak("Which app should I use?")
                print("🎤 Say the app name...")
                app_name_audio = listen_and_transcribe(duration=3)
                if app_name_audio:
                    app_name = app_name_audio.strip()
                    print(f"   📝 App: '{app_name}'")

            if not app_name or not task:
                speak("I need both an app name and a task. Please try again.")
                continue

            speak(f"Got it. Working on {app_name}.")
            task_count += 1
            print(f"\n--- Voice Task #{task_count} ---")
            start_daemon(task, app_name)
            print()

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            speak("Goodbye!")
            break


if __name__ == "__main__":
    args = sys.argv[1:]

    if "--voice" in args or "-v" in args:
        voice_loop()
    else:
        interactive_loop()
