from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

@dataclass
class UniversalNode:
    """
    The Universal Node Schema.
    This is the clean, OS-agnostic format that the AI will see, completely abstracting away
    messy OS-specific API details (like macOS AXUIElement or Windows UIA).
    """
    id: str
    role: str            # Standardized role (e.g., 'Button', 'TextField', 'List', 'Window')
    title: Optional[str] = None
    value: Optional[str] = None
    description: Optional[str] = None
    bounds: Dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0})
    is_actionable: bool = False
    children_ids: List[str] = field(default_factory=list)
    xpath: Optional[str] = None
    spatial_context: Optional[str] = None
    
    # We can store raw OS data here if the execution layer needs it, but it should be hidden from the AI prompt.
    _raw_data: Optional[Any] = field(default=None, repr=False, compare=False)

    def to_llm_dict(self) -> dict:
        """Returns a clean dictionary specifically formatted for the LLM context (dropping nulls to save tokens)."""
        d = {
            "id": self.id,
            "role": self.role,
        }
        if self.title:
            d["title"] = self.title
        if self.value:
            d["value"] = self.value
        if self.description:
            d["description"] = self.description
        if self.xpath:
            d["xpath"] = self.xpath
        if self.spatial_context:
            d["spatial_context"] = self.spatial_context
        # We might not even need bounds for the LLM if we use ID-based execution, 
        # but sometimes the LLM likes spatial context.
        return d
