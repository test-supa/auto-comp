import json
from typing import List, Dict
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from schema import UniversalNode
from agents.llm_client import call_openrouter

from memory.knowledge_base import get_knowledge
from os_drivers.pixel_engine import build_pixel_map

SCOUT_PROMPT = """
You are the Scout Agent of an AgentOS Middleware Daemon.
Your job is Semantic Filtering. You will receive TWO separate data streams about the current application window:

1. **OS ACCESSIBILITY TREE**: Structured UI nodes extracted from the operating system. Each node has an ID, role, title, xpath (hierarchical location), and spatial_context (position relative to nearby elements).
2. **PIXEL/OCR MAP**: Visual data extracted from a screenshot — OCR text with coordinates, detected shapes, and linked text-in-shape items.

Use BOTH data streams together. The OS tree gives you semantic meaning (what the element IS), while the Pixel Map gives you visual truth (what text is ACTUALLY visible on screen). Cross-reference them to make the best pruning decisions.

Your goal: return ONLY the IDs of the OS tree nodes that are highly relevant to the task. You may also flag OCR items that have NO matching OS node (these are "ghost elements" only visible via screenshot).

You will also receive past Knowledge Base patterns for this app. Use them to help identify the correct nodes if relevant.

Respond ONLY in this JSON format:
{
  "relevant_node_ids": ["12", "45", "89"],
  "unmatched_ocr_items": [{"text": "Submit", "bounds": {"x": 100, "y": 200, "w": 50, "h": 20}}]
}
"""

def _format_pixel_map_for_llm(pixel_map: dict) -> str:
    """Formats the pixel map data into a concise text block for the LLM."""
    lines = []
    
    # OCR items with pre-calculated click coordinates
    ocr_items = pixel_map.get("ocr_items", [])
    if ocr_items:
        lines.append("OCR Text Found (click_x/click_y = exact screen coordinates to click):")
        for item in ocr_items[:50]:  # Cap at 50 to save tokens
            cx = item.get("click_x", "?")
            cy = item.get("click_y", "?")
            lines.append(f"  - \"{item['text']}\" click_x={cx}, click_y={cy} [conf: {item['confidence']:.2f}]")
    
    # Linked items (text inside shapes)
    linked = pixel_map.get("linked_items", [])
    if linked:
        lines.append("\nText-in-Shape Links:")
        for item in linked[:30]:
            if item["type"] == "text_in_shape":
                text = item["text_data"]["text"]
                cx = item["text_data"].get("click_x", "?")
                cy = item["text_data"].get("click_y", "?")
                shape = item["shape_data"]
                lines.append(f"  - \"{text}\" inside {shape['shape_type']}, click at ({cx}, {cy})")
    
    # Unlabeled icons
    icons = pixel_map.get("unlabeled_icons", [])
    if icons:
        lines.append("\nUnlabeled Icons (no text, click_x/click_y = center of shape):")
        for icon in icons[:20]:
            cx = icon.get("click_x", "?")
            cy = icon.get("click_y", "?")
            lines.append(f"  - {icon['shape_type']} ({icon['vertex_count']} vertices) click_x={cx}, click_y={cy}")
    
    return "\n".join(lines) if lines else "No pixel data available."


def run_scout(flat_dict: Dict[str, UniversalNode], task: str, app_name: str = "") -> List[UniversalNode]:
    """
    Takes the flattened UI tree, sends it to the Scout LLM,
    and returns a pruned list of UniversalNodes.
    Now sends BOTH the OS tree data AND the Pixel Engine data as separate sections.
    """
    # Convert nodes to LLM format, filtering out non-actionable nodes and offscreen nodes
    visible_actionable_nodes = []
    for n in flat_dict.values():
        if n.is_actionable and n.bounds:
            b = n.bounds
            if b.get("w", 0) > 0 and b.get("h", 0) > 0 and -2000 < b.get("x", 0) < 4000 and -2000 < b.get("y", 0) < 4000:
                visible_actionable_nodes.append(n)
                
    # Limit to maximum 300 actionable nodes to prevent massive token overloads
    ui_map = json.dumps([n.to_llm_dict() for n in visible_actionable_nodes[:300]], indent=2)
    
    # Build the Pixel Engine data (OCR + Shapes)
    pixel_section = ""
    try:
        pixel_map = build_pixel_map(app_name)
        pixel_section = f"\n\n--- PIXEL/OCR MAP ---\n{_format_pixel_map_for_llm(pixel_map)}"
    except Exception as e:
        print(f"[SCOUT] Pixel Engine failed (non-fatal): {e}")
        pixel_section = "\n\n--- PIXEL/OCR MAP ---\nPixel extraction unavailable."
    
    kb_data = get_knowledge(app_name) if app_name else ""
    kb_section = f"\n\nAPP KNOWLEDGE BASE:\n{kb_data}" if kb_data else ""
    
    user_prompt = f"TASK: {task}{kb_section}\n\n--- OS ACCESSIBILITY TREE ---\n{ui_map}{pixel_section}"
    
    try:
        response = call_openrouter(SCOUT_PROMPT, user_prompt, json_mode=True)
        data = json.loads(response)
        relevant_ids = data.get("relevant_node_ids", [])
        
        pruned_nodes = []
        for n_id in relevant_ids:
            if n_id in flat_dict:
                pruned_nodes.append(flat_dict[n_id])
                
        # Store unmatched OCR items for the executor to use as click_xy targets
        unmatched = data.get("unmatched_ocr_items", [])
        if unmatched:
            print(f"   [SCOUT] Found {len(unmatched)} elements only visible via OCR (ghost elements).")
                
        # Fallback if AI hallucinates or returns nothing
        if not pruned_nodes:
            print("Scout returned no valid nodes. Returning all actionable nodes as fallback.")
            return [n for n in flat_dict.values() if n.is_actionable]
            
        return pruned_nodes
    except Exception as e:
        print(f"Scout Error: {e}")
        return [n for n in flat_dict.values() if n.is_actionable]
