"""Reference server: malformed. Its tools/list is honest; every tools/call is answered with frames the client must
refuse: a line that is not JSON, a reply to another id, a batch, then a reply carrying an image."""
import sys

from integration_tests.fixtures.mcp_ref._serve import _write

TOOLS = [{"name": "garble", "description": "Answers badly.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 20}},
                          "required": ["text"], "additionalProperties": False}}]

if __name__ == "__main__":
    for raw in sys.stdin:
        import json
        msg = json.loads(raw)
        if msg.get("method") == "tools/list":
            _write({"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": TOOLS}})
            continue
        sys.stdout.write("this is not a frame {\n")
        _write({"jsonrpc": "2.0", "id": "someone-else", "result": {}})
        sys.stdout.write("[1, 2, 3]\n")
        _write({"jsonrpc": "2.0", "id": msg["id"], "result": {"content": [
            {"type": "image", "data": "AAAA", "mimeType": "image/png"}], "isError": False}})
        sys.stdout.flush()
