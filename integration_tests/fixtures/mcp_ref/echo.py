"""Reference server: echo. One tool that returns the text it is given."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "echo", "description": "Returns the text it is given.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 200}},
                          "required": ["text"], "additionalProperties": False}}]

if __name__ == "__main__":
    serve(lambda: TOOLS, lambda name, a: text(str(a.get("text"))) if name == "echo" else text("unknown", True))
