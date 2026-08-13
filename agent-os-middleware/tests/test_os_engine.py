"""
Tests for the OS Engine upgrade (X-Path and Spatial Mapping).
Runs against Calculator app which must be open.
"""
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def test_os_engine():
    """Test X-Path and Spatial Context extraction on Calculator."""
    from os_drivers.macos_extractor import extract_app_tree_by_name
    
    print("=" * 60)
    print("TEST: OS Engine (X-Path + Spatial Mapping)")
    print("=" * 60)
    
    flat_dict = extract_app_tree_by_name("Calculator")
    
    if not flat_dict:
        print("❌ FAIL: Could not extract Calculator. Is it open?")
        return False
    
    print(f"✅ Extracted {len(flat_dict)} nodes from Calculator.")
    
    # Test 1: X-Path is populated
    nodes_with_xpath = [n for n in flat_dict.values() if n.xpath]
    print(f"\n--- Test 1: X-Path ---")
    print(f"  Nodes with X-Path: {len(nodes_with_xpath)} / {len(flat_dict)}")
    
    if len(nodes_with_xpath) == 0:
        print("  ❌ FAIL: No nodes have X-Path populated!")
        return False
    
    # Show a few examples
    actionable_with_xpath = [n for n in flat_dict.values() if n.is_actionable and n.xpath]
    for n in actionable_with_xpath[:5]:
        print(f"  ✅ [{n.role}] title='{n.title}' xpath='{n.xpath}'")
    
    # Test 2: Spatial Context is populated for actionable nodes
    nodes_with_spatial = [n for n in flat_dict.values() if n.is_actionable and n.spatial_context]
    print(f"\n--- Test 2: Spatial Context ---")
    print(f"  Actionable nodes with spatial_context: {len(nodes_with_spatial)}")
    
    if len(nodes_with_spatial) == 0:
        print("  ❌ FAIL: No actionable nodes have spatial_context!")
        return False
    
    for n in nodes_with_spatial[:5]:
        print(f"  ✅ [{n.role}] title='{n.title}' spatial='{n.spatial_context}'")
    
    # Test 3: to_llm_dict() includes new fields
    print(f"\n--- Test 3: to_llm_dict() output ---")
    sample = nodes_with_spatial[0]
    llm_dict = sample.to_llm_dict()
    
    has_xpath = "xpath" in llm_dict
    has_spatial = "spatial_context" in llm_dict
    
    print(f"  xpath in LLM dict: {'✅' if has_xpath else '❌'}")
    print(f"  spatial_context in LLM dict: {'✅' if has_spatial else '❌'}")
    print(f"  Full LLM dict: {json.dumps(llm_dict, indent=2)}")
    
    if not has_xpath or not has_spatial:
        print("  ❌ FAIL: New fields missing from LLM dict!")
        return False
    
    print(f"\n✅ ALL OS ENGINE TESTS PASSED")
    return True


if __name__ == "__main__":
    success = test_os_engine()
    sys.exit(0 if success else 1)
