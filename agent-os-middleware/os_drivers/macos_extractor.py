import ApplicationServices
import Foundation
from typing import List, Optional, Dict
import sys
import os

# Add parent directory to path so we can import schema
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from schema import UniversalNode

# Roles we generally want to ignore at the extraction layer to save AI tokens.
# These are usually invisible wrappers or structural layout nodes with no actionable value.
IGNORED_ROLES = {
    "AXUnknown",
    "AXGroup",  # Often just a container, though sometimes actionable. We will prune if it has no title/action.
    "AXLayoutArea",
    "AXScrollArea" # We might need this for scrolling, so we have to be careful! Actually, let's keep ScrollArea but ignore generic Groups without descriptions.
}

def _get_attribute(element, attr_name):
    """Helper to safely get an AXUIElement attribute."""
    error, value = ApplicationServices.AXUIElementCopyAttributeValue(element, attr_name, None)
    if error == ApplicationServices.kAXErrorSuccess:
        return value
    return None

def _get_bounds(element) -> Dict[str, float]:
    """Extracts the physical bounding box (x, y, w, h) of the element."""
    bounds = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}
    
    pos_val = _get_attribute(element, "AXPosition")
    if pos_val:
        success, point = ApplicationServices.AXValueGetValue(pos_val, ApplicationServices.kAXValueCGPointType, None)
        if success:
            bounds["x"] = point.x
            bounds["y"] = point.y
            
    size_val = _get_attribute(element, "AXSize")
    if size_val:
        success, size = ApplicationServices.AXValueGetValue(size_val, ApplicationServices.kAXValueCGSizeType, None)
        if success:
            bounds["w"] = size.width
            bounds["h"] = size.height
            
    return bounds

def _is_actionable(element, role: str) -> bool:
    """Determine if a node is something the agent can interact with."""
    # Actionable roles
    if role in ["AXButton", "AXTextField", "AXTextArea", "AXCheckBox", "AXRadioButton", "AXMenuItem", "AXLink", "AXPopUpButton", "AXSearchField"]:
        return True
    
    # Scrollable areas are actionable via the 'scroll' command
    if role in ["AXList", "AXTable", "AXScrollArea", "AXOutline"]:
        return True
        
    return False

def _map_macos_to_universal(element, node_id_counter: list, flat_dict: dict, parent_path: str = "") -> Optional[UniversalNode]:
    """Translates a raw macOS AXUIElement into our UniversalNode schema, adding it to flat_dict."""
    role = _get_attribute(element, "AXRole")
    if not role:
        return None
        
    title = _get_attribute(element, "AXTitle")
    value_obj = _get_attribute(element, "AXValue")
    value = str(value_obj) if value_obj is not None else None
    
    identifier = _get_attribute(element, "AXIdentifier")
    desc = _get_attribute(element, "AXDescription")
    role_desc = _get_attribute(element, "AXRoleDescription")
    
    # Try to find a good description
    description = None
    if desc:
        description = desc
    elif identifier:
        description = identifier
    elif role_desc:
        description = role_desc
    
    # Programmatic Pruning: Skip utterly useless layout nodes that have no semantic value
    if role == "AXGroup" and not title and not value and not description:
        pass

    bounds = _get_bounds(element)
    
    # Filter out nodes that have 0 size (they are invisible)
    if bounds["w"] == 0 or bounds["h"] == 0:
        return None
        
    node_id = str(node_id_counter[0])
    node_id_counter[0] += 1
    
    is_action = _is_actionable(element, role)
    
    # Strip the "AX" prefix to make it more universal
    clean_role = role[2:] if role.startswith("AX") else role
    
    current_segment = title or description or clean_role
    current_path = f"{parent_path} > {current_segment}" if parent_path else current_segment
    
    u_node = UniversalNode(
        id=node_id,
        role=clean_role,
        title=title,
        value=value,
        description=description,
        bounds=bounds,
        is_actionable=is_action,
        xpath=current_path,
        _raw_data=element
    )
    
    # Add to flat dictionary
    flat_dict[u_node.id] = u_node
    
    # Process children recursively
    children = _get_attribute(element, "AXChildren")
    if children:
        # Cap children to max 100 per node to prevent massive IPC latency on huge lists (e.g. 10,000 emails in Mail)
        for child in children[:100]:
            child_node = _map_macos_to_universal(child, node_id_counter, flat_dict, parent_path=current_path)
            if child_node:
                u_node.children_ids.append(child_node.id)
                
    return u_node


def _compute_spatial_relationships(flat_dict: Dict[str, UniversalNode]):
    actionable_nodes = [n for n in flat_dict.values() if n.is_actionable]
    named_nodes = [n for n in flat_dict.values() if (n.title or n.description)]
    
    for u_node in actionable_nodes:
        cx = u_node.bounds["x"] + u_node.bounds["w"] / 2
        cy = u_node.bounds["y"] + u_node.bounds["h"] / 2
        
        nearest_node = None
        min_dist = 200.0
        
        for n_node in named_nodes:
            if n_node.id == u_node.id:
                continue
            nx = n_node.bounds["x"] + n_node.bounds["w"] / 2
            ny = n_node.bounds["y"] + n_node.bounds["h"] / 2
            
            dist = ((cx - nx) ** 2 + (cy - ny) ** 2) ** 0.5
            if dist < min_dist:
                min_dist = dist
                nearest_node = n_node
                
        if nearest_node:
            nx = nearest_node.bounds["x"] + nearest_node.bounds["w"] / 2
            ny = nearest_node.bounds["y"] + nearest_node.bounds["h"] / 2
            
            vert = "above" if cy < ny else "below"
            horz = "left of" if cx < nx else "right of"
            
            name = nearest_node.title or nearest_node.description
            
            if abs(cy - ny) > abs(cx - nx):
                rel = vert
            else:
                rel = horz
                
            u_node.spatial_context = f"{rel} '{name}'"

def extract_app_tree_by_name(app_name: str) -> Optional[Dict[str, UniversalNode]]:
    """
    Extracts the UI tree for a specific application by name and returns a flattened dict of all nodes.
    """
    # Import AppKit dynamically for NSWorkspace
    try:
        from AppKit import NSWorkspace
    except ImportError:
        print("Error: AppKit not available.")
        return None
        
    apps = NSWorkspace.sharedWorkspace().runningApplications()
    target_app = None
    for app in apps:
        if app.localizedName() == app_name:
            target_app = app
            break
            
    if not target_app:
        print(f"App '{app_name}' is not running.")
        return None
        
    pid = target_app.processIdentifier()
    app_element = ApplicationServices.AXUIElementCreateApplication(pid)
    
    windows = _get_attribute(app_element, "AXWindows")
    if not windows or len(windows) == 0:
        print(f"App '{app_name}' has no visible windows.")
        return None
        
    # Grab the first window
    node_id_counter = [1]
    flat_dict = {}
    _map_macos_to_universal(windows[0], node_id_counter, flat_dict)
    _compute_spatial_relationships(flat_dict)
    return flat_dict

if __name__ == "__main__":
    # Quick test
    tree = extract_app_tree_by_name("Calculator")
    if tree:
        print(f"Extracted active window. Root: {tree.role} (ID: {tree.id})")
        print(f"Direct children count: {len(tree.children_ids)}")
    else:
        print("No active window found.")
