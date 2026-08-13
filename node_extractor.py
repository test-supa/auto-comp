import ApplicationServices
import AppKit
import json

def get_active_window():
    """Gets the currently active window's AXUIElement."""
    system_wide = ApplicationServices.AXUIElementCreateSystemWide()
    
    # Get the focused application
    error, focused_app = ApplicationServices.AXUIElementCopyAttributeValue(
        system_wide, "AXFocusedApplication", None
    )
    if error != 0 or not focused_app:
        return None
        
    # Get the focused window of the application
    error, focused_window = ApplicationServices.AXUIElementCopyAttributeValue(
        focused_app, "AXFocusedWindow", None
    )
    if error != 0 or not focused_window:
        return None
        
    return focused_window

def extract_node_data(element, node_id_counter, depth=0, max_depth=10):
    """Recursively extracts data from an AXUIElement."""
    if depth > max_depth:
        return None, node_id_counter
        
    node = {}
    
    # Get Role
    error, role = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXRole", None)
    if error == 0 and role:
        node["role"] = role
    else:
        return None, node_id_counter # Skip elements without a role
        
    # Skip useless structural roles to keep tree clean
    if role in ["AXUnknown", "AXGroup", "AXWindow"] and depth > 0:
        pass # We might still want their children
        
    # Get Title/Value
    error, title = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXTitle", None)
    if error == 0 and title:
        node["title"] = title
    else:
        error, value = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXValue", None)
        if error == 0 and value and isinstance(value, str):
            node["title"] = value

    # Only assign ID to interactive or named elements to save context length
    is_interactive = role in ["AXButton", "AXTextField", "AXTextArea", "AXLink", "AXMenuItem", "AXCheckBox", "AXRadioButton"]
    has_text = "title" in node and node["title"].strip() != ""
    
    if is_interactive or has_text:
        node["id"] = node_id_counter
        node_id_counter += 1
        
        # Get Position and Size
        error, position_val = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXPosition", None)
        error2, size_val = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXSize", None)
        
        if error == 0 and error2 == 0 and position_val and size_val:
            success, position = ApplicationServices.AXValueGetValue(position_val, ApplicationServices.kAXValueCGPointType, None)
            success2, size = ApplicationServices.AXValueGetValue(size_val, ApplicationServices.kAXValueCGSizeType, None)
            if success and success2:
                node["bounds"] = {
                    "x": int(position.x),
                    "y": int(position.y),
                    "w": int(size.width),
                    "h": int(size.height)
                }

    # Get Children
    error, children = ApplicationServices.AXUIElementCopyAttributeValue(element, "AXChildren", None)
    if error == 0 and children:
        child_nodes = []
        for child in children:
            child_node, node_id_counter = extract_node_data(child, node_id_counter, depth + 1, max_depth)
            if child_node:
                child_nodes.append(child_node)
        if child_nodes:
            node["children"] = child_nodes
            
    # If a structural node has no title and no children, drop it
    if "id" not in node and "children" not in node:
        return None, node_id_counter
        
    return node, node_id_counter

def get_ui_tree():
    """Returns a JSON string of the current UI tree."""
    window = get_active_window()
    if not window:
        return json.dumps({"error": "No active window found"})
        
    tree, _ = extract_node_data(window, node_id_counter=1)
    return json.dumps(tree, indent=2)

if __name__ == "__main__":
    print(get_ui_tree())
