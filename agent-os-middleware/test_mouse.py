import time
from pynput import mouse
from AppKit import NSWorkspace

def on_click(x, y, button, pressed):
    if pressed and button == mouse.Button.left:
        active_app = NSWorkspace.sharedWorkspace().frontmostApplication()
        app_name = active_app.localizedName() if active_app else "Unknown"
        print(f"Click at ({x}, {y}) on app {app_name}")
        # Stop after 2 clicks
        if not hasattr(on_click, 'count'):
            on_click.count = 0
        on_click.count += 1
        if on_click.count >= 2:
            return False

print("Listening for 2 clicks...")
with mouse.Listener(on_click=on_click) as listener:
    listener.join()
print("Done")
