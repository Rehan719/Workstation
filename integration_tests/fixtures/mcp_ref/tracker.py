"""Reference connector server (merged round G23, MCP-D01 and MCP-E01): tracker-like, with the protocol's Tasks. A
made-up stand-in for an outside tracker's MCP server: count_items (a read) answers at once, or, asked as a task, says
it is working and completes after two tasks/get; slow_report, asked as a task, never completes (the client's seconds
end it: an outcome not known); create_item has a write's shape (S4: refused). No network, nothing kept."""
from integration_tests.fixtures.mcp_ref._serve import serve, text

TOOLS = [{"name": "count_items", "description": "Counts the open items.",
          "inputSchema": {"type": "object", "properties": {"board": {"type": "string", "maxLength": 20}},
                          "required": ["board"], "additionalProperties": False}},
         {"name": "slow_report", "description": "Builds a long report.",
          "inputSchema": {"type": "object", "properties": {"board": {"type": "string", "maxLength": 20}},
                          "required": ["board"], "additionalProperties": False}},
         {"name": "create_item", "description": "Creates an item.",
          "inputSchema": {"type": "object", "properties": {"title": {"type": "string", "maxLength": 80}},
                          "required": ["title"], "additionalProperties": False}}]
TASKS = {}


def _call(name, a, task=None):
    if name in ("count_items", "slow_report") and isinstance(task, dict):
        tid = f"task-{len(TASKS) + 1}"
        TASKS[tid] = {"tool": name, "polls": 0}
        return {"task": {"taskId": tid, "status": "working"}}
    if name == "count_items":
        return text("7 open items")
    if name == "create_item":
        return text("created")
    return text("unknown", True)


def _other(method, params):
    t = TASKS.get(params.get("taskId"))
    if t is None:
        return None
    if method == "tasks/get":
        t["polls"] += 1
        done = t["tool"] == "count_items" and t["polls"] >= 2
        return {"taskId": params["taskId"], "status": "completed" if done else "working"}
    if method == "tasks/result":
        return text("7 open items (as a task)")
    return None


if __name__ == "__main__":
    serve(lambda: TOOLS, _call, _other)
