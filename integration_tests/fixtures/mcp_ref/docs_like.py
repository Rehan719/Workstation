"""Reference connector server (merged round G23, MCP-E01): documents-like. A made-up stand-in for an outside documents
service's MCP server: a search (a read, S0) and an update (a write's shape, S4: refused). No network, nothing kept."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "search_docs", "description": "Searches document titles.",
          "inputSchema": {"type": "object", "properties": {"words": {"type": "string", "maxLength": 50}},
                          "required": ["words"], "additionalProperties": False}},
         {"name": "update_doc", "description": "Replaces a document's text.",
          "inputSchema": {"type": "object", "properties": {"doc": {"type": "string", "maxLength": 20},
                                                           "text": {"type": "string", "maxLength": 400}},
                          "required": ["doc", "text"], "additionalProperties": False}}]

if __name__ == "__main__":
    serve(lambda: TOOLS, lambda name, a: text("Price list 2026 (made up); Opening hours (made up)")
          if name == "search_docs" else text("updated") if name == "update_doc" else text("unknown", True))
