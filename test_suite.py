import unittest
import json
from node_extractor import get_ui_tree
from brain import decide_next_action
from executor import _find_bounds_for_node

class TestJarvisNative(unittest.TestCase):

    def test_node_extractor(self):
        """Test if the accessibility node extractor returns valid JSON."""
        print("Testing node_extractor...")
        tree_json = get_ui_tree()
        self.assertIsInstance(tree_json, str)
        
        # Should be valid JSON
        tree_dict = json.loads(tree_json)
        self.assertIsInstance(tree_dict, dict)
        
        # It will either return an error (no window) or a tree with a role
        if "error" in tree_dict:
            self.assertEqual(tree_dict["error"], "No active window found")
        else:
            self.assertIn("role", tree_dict)

    def test_brain_decision(self):
        """Test if the LLM brain can make a basic decision using the API key."""
        print("Testing brain.py OpenRouter connection...")
        # Create a dummy UI tree
        dummy_tree = {
            "role": "AXWindow",
            "children": [
                {"id": 1, "role": "AXButton", "title": "Submit"}
            ]
        }
        
        try:
            action = decide_next_action("Click the submit button", json.dumps(dummy_tree))
            self.assertIsInstance(action, dict)
            self.assertIn("action", action)
            print(f"Brain responded with: {action}")
        except Exception as e:
            self.fail(f"Brain threw an exception: {e}")

    def test_executor_bounds_finder(self):
        """Test the recursive bounds finder in executor.py"""
        print("Testing executor._find_bounds_for_node...")
        dummy_tree = {
            "id": 10,
            "bounds": {"x": 0, "y": 0, "w": 100, "h": 100},
            "children": [
                {
                    "id": 11,
                    "bounds": {"x": 10, "y": 10, "w": 20, "h": 20}
                }
            ]
        }
        
        # Test finding root
        bounds = _find_bounds_for_node(dummy_tree, 10)
        self.assertEqual(bounds, {"x": 0, "y": 0, "w": 100, "h": 100})
        
        # Test finding child
        bounds_child = _find_bounds_for_node(dummy_tree, 11)
        self.assertEqual(bounds_child, {"x": 10, "y": 10, "w": 20, "h": 20})
        
        # Test finding non-existent
        bounds_none = _find_bounds_for_node(dummy_tree, 99)
        self.assertIsNone(bounds_none)

if __name__ == '__main__':
    unittest.main()
