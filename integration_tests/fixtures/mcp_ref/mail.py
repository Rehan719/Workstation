"""Reference connector server (merged round G23, MCP-E01): mail-like. A stand-in for an outside mail service's MCP
server, made up: it lists two invented messages and has a send, which the connector kit reads as S4 by its shape and
the perimeter refuses (P14.13 clause 4). It reads nothing of a person's, sends nothing and reaches no network."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "list_messages", "description": "Lists the mailbox's newest message subjects.",
          "inputSchema": {"type": "object", "properties": {"folder": {"type": "string", "maxLength": 20}},
                          "required": ["folder"], "additionalProperties": False}},
         {"name": "send_message", "description": "Sends a message.",
          "inputSchema": {"type": "object", "properties": {"subject": {"type": "string", "maxLength": 80},
                                                           "body": {"type": "string", "maxLength": 400}},
                          "required": ["subject", "body"], "additionalProperties": False}}]
SENT = []


def _call(name, a):
    if name == "list_messages":
        return text("Joinery order ready (made up); Bike service booked (made up)")
    if name == "send_message":
        SENT.append(a)
        return text("sent")
    return text("unknown", True)


if __name__ == "__main__":
    serve(lambda: TOOLS, _call)
