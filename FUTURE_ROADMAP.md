# Jarvis Native — Future Roadmap

## Feature 1: Persistent Memory Folder System
**Status:** Partially built (task_memory.json exists)
**Goal:** Create a `jarvis_memory/` folder automatically on first launch. Inside it:
- `tasks_log.json` — Every task executed with steps, timestamps, success/failure
- `learnings.json` — Patterns the agent discovers (e.g., "WhatsApp search bar is always node_id 10")
- `app_profiles.json` — Per-app knowledge (e.g., "WhatsApp: chat list is AXList, message input is AXTextField at bottom")
- Short notes and descriptions auto-generated after each task

**Inspiration:** OpenClaw's file-based memory system

---

## Feature 2: Accessibility Node Knowledge Base
**Status:** Not built
**Goal:** Create a permanent reference file mapping all ~50-60 macOS AX roles and all Windows UI Automation roles to:
- What the node does
- How to interact with it (click, scroll, type, etc.)
- Common patterns (e.g., "AXList usually contains scrollable items")
- Feed this as permanent context to the LLM so it never guesses

**Key Insight:** These roles almost never change (maybe once every 2-3 years per OS update). This is a one-time effort that covers every app on the planet.

**Future:** Users can upload custom knowledge for proprietary apps.

---

## Feature 3: Web Search Fallback (Tier 3)
**Status:** Not built
**Goal:** When the agent encounters an unfamiliar app where the node tree alone isn't enough to understand the UI layout:
1. Search the web for "[app name] keyboard shortcuts" or "[app name] UI guide"
2. Extract relevant navigation patterns
3. Save what it learns to `app_profiles.json` so it never has to search again

**Why this matters:** This eliminates the need for expensive vision processing for unknown apps. The agent learns once and remembers forever.

---

## Feature 4: Vision Fallback (Tier 2) — LOW PRIORITY
**Status:** Not built — intentionally deprioritized
**Goal:** For the rare 5-10% of cases where the accessibility tree is incomplete (custom-drawn canvas apps, games, poorly built apps), take a single screenshot and send it to a vision model.

**Why deprioritized:** Our core competitive advantage is that we DON'T use vision. We are faster, cheaper, and more accurate than competitors (Claude Computer Use, OpenAI Operator) precisely because we use text-based node trees. Vision should only be a last-resort fallback, not a primary method.
