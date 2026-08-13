import json
import uuid
import os

DB_FILE = os.path.join(os.path.dirname(__file__), "kb_db.json")

class KnowledgeBase:
    def __init__(self):
        self.db_file = DB_FILE
        if not os.path.exists(self.db_file):
            with open(self.db_file, "w") as f:
                json.dump([], f)

    def _load_data(self):
        with open(self.db_file, "r") as f:
            return json.load(f)

    def _save_data(self, data):
        with open(self.db_file, "w") as f:
            json.dump(data, f, indent=4)

    def add_guideline(self, tag: str, text: str):
        """Adds a guideline or context text to the Knowledge Base, associated with a tag."""
        data = self._load_data()
        doc_id = str(uuid.uuid4())
        data.append({
            "id": doc_id,
            "tag": tag,
            "text": text
        })
        self._save_data(data)
        print(f"[KnowledgeBase] Added guideline for tag '{tag}' (ID: {doc_id})")

    def query_kb(self, query_text: str, tags: list = None, n_results: int = 3) -> str:
        """
        Queries the knowledge base for relevant context.
        Uses exact tag matching.
        """
        data = self._load_data()
        
        if not data:
            return ""

        results = []
        for item in data:
            if tags and item.get("tag") in tags:
                results.append(item["text"])
            elif not tags:
                # If no tags provided, naive keyword matching as fallback
                if any(word.lower() in item["text"].lower() for word in query_text.split()):
                    results.append(item["text"])

        # Limit to n_results
        results = results[:n_results]

        if not results:
            return ""

        return "\n\n".join(results)

# Standalone execution for testing/adding data
if __name__ == "__main__":
    import sys
    kb = KnowledgeBase()
    
    if len(sys.argv) > 1 and sys.argv[1] == "add":
        if len(sys.argv) < 4:
            print("Usage: python knowledge_base.py add <tag> <text>")
            sys.exit(1)
        tag = sys.argv[2]
        text = sys.argv[3]
        kb.add_guideline(tag, text)
        print("Done.")
    elif len(sys.argv) > 1 and sys.argv[1] == "query":
        if len(sys.argv) < 3:
            print("Usage: python knowledge_base.py query <query_text> [tag1,tag2]")
            sys.exit(1)
        q = sys.argv[2]
        tags = sys.argv[3].split(",") if len(sys.argv) > 3 else None
        res = kb.query_kb(q, tags)
        print("--- QUERY RESULTS ---")
        print(res)
        print("---------------------")
