import sys
import os
import ApplicationServices

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from os_drivers.macos_extractor import _get_attribute, _map_macos_to_universal

def test_extract():
    system_wide = ApplicationServices.AXUIElementCreateSystemWide()
    focused_app = _get_attribute(system_wide, "AXFocusedApplication")
    
    if not focused_app:
        print("No focused app.")
        
        # Fallback to finding the first app with windows
        apps = ApplicationServices.NSWorkspace.sharedWorkspace().runningApplications()
        print(f"Running apps: {len(apps)}")
        return
        
    print(f"Focused App: {_get_attribute(focused_app, 'AXTitle')}")
    
    focused_window = _get_attribute(focused_app, "AXFocusedWindow")
    if not focused_window:
        print("No focused window.")
        # Try getting all windows
        windows = _get_attribute(focused_app, "AXWindows")
        if windows and len(windows) > 0:
            focused_window = windows[0]
            print(f"Fell back to first window: {_get_attribute(focused_window, 'AXTitle')}")
        else:
            return
            
    node_id_counter = [1]
    tree = _map_macos_to_universal(focused_window, node_id_counter)
    
    if tree:
        print(f"\nExtracted Tree Root: {tree.role} (ID: {tree.id})")
        print(f"Title: {tree.title}")
        print(f"Actionable: {tree.is_actionable}")
        print(f"Direct Children: {len(tree.children_ids)}")

if __name__ == "__main__":
    test_extract()
