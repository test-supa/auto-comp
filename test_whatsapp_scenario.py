import json
from brain import decide_next_action

dummy_tree = {
    "role": "AXWindow",
    "title": "Desktop"
}

command = "Open WhatsApp and scroll below to go to the numbers below and then scroll at least 30 numbers and then go and pick any of them and write hi."

action = decide_next_action(command, json.dumps(dummy_tree))
print(f"Action 1 (Desktop): {action}")

# Now pretend Spotlight is open
dummy_tree_spotlight = {
    "role": "AXWindow",
    "title": "Spotlight",
    "children": [{"role": "AXTextField", "title": "Search"}]
}
action2 = decide_next_action(command + " (I just pressed Cmd+Space to open spotlight, what now?)", json.dumps(dummy_tree_spotlight))
print(f"Action 2 (Spotlight): {action2}")

# Now pretend WhatsApp is open
dummy_tree_whatsapp = {
    "role": "AXWindow",
    "title": "WhatsApp",
    "children": [
        {"role": "AXList", "title": "Chats"},
        {"role": "AXTextField", "title": "Type a message"}
    ]
}
action3 = decide_next_action("Scroll down 30 times in the chat list and pick a random number to say hi.", json.dumps(dummy_tree_whatsapp))
print(f"Action 3 (WhatsApp): {action3}")
