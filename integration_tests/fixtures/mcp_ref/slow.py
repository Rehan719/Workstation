"""Reference server: slow. Its one tool never answers within the call's ceiling (the client's timeout leg)."""
import time

from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "wait", "description": "Waits.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 20}},
                          "required": ["text"], "additionalProperties": False}}]


def _call(name, a):
    time.sleep(600)
    return text("late")


if __name__ == "__main__":
    serve(lambda: TOOLS, _call)
