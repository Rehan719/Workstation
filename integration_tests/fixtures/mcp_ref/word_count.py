"""Reference server: word_count. One tool that counts the words of a text."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "count_words", "description": "Counts the words of a text.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 2000}},
                          "required": ["text"], "additionalProperties": False}}]

if __name__ == "__main__":
    serve(lambda: TOOLS,
          lambda name, a: text(str(len(str(a.get("text")).split()))) if name == "count_words" else text("x", True))
