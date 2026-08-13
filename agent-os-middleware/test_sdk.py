import time
import subprocess
from agent_os_sdk import AgentOS

def run_calculator_macro():
    print("--- Starting Lightning-Fast SDK Macro ---")
    
    # 1. Open Calculator
    print("Launching Calculator...")
    subprocess.run("open -a Calculator", shell=True)
    time.sleep(2)  # Wait for UI to render
    
    # 2. Instantiate our Custom AgentOS SDK for Calculator
    agent = AgentOS("Calculator")
    
    # 3. Perform programmatic clicks without ANY AI latency
    print("Executing steps...")
    
    # Since Calculator buttons have titles like '8', 'multiply', '2', 'equals', 
    # we can use our dynamic click_by_title method
    
    # Press 'C' first to clear any old calculations
    agent.click_by_title("clear")
    time.sleep(0.2)
    
    agent.click_by_title("8")
    time.sleep(0.2)
    
    agent.click_by_title("multiply")
    time.sleep(0.2)
    
    agent.click_by_title("2")
    time.sleep(0.2)
    
    agent.click_by_title("equals")
    time.sleep(0.2)
    
    print("--- Macro Completed ---")

if __name__ == "__main__":
    run_calculator_macro()
