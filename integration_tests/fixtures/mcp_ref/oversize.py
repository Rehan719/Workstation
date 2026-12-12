"""Reference server: oversize. Its one tool answers with a result past the client's 256 KB ceiling."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "big", "description": "Answers at length.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 20}},
                          "required": ["text"], "additionalProperties": False}}]

if __name__ == "__main__":
    serve(lambda: TOOLS, lambda name, a: text("x" * (300 * 1024)))
