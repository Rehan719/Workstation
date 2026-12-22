"""W3323 (AP-24, P17.23; merged round G34) - THE ACP AGENT: a thin Agent Client Protocol face over MCP-A03, OFF.

  __main__.py   python -m agentic_core.interop.acp_agent --grant <id>: an editor on the Owner's machine starts it over
                stdio. It refuses to start unless ACP_AGENT is exactly "true" (a protected setting, among
                contain.SWITCHES, off), stdin is not a terminal, and MCP-A03's own start conditions hold on the
                face's own PERMITTED_USE row (acp_editor_host_owner_machine, G73: admitted with the Owner's dated
                decision; a current grant of this sign-in mode and data root). It never listens on a port: stdio only.
  handlers.py   the ACP methods over the stdio protocol core (agentic_core/mcp/wire.py): initialize, authenticate (the
                editor's peer signature, whatever AUTH_ENABLED says), session/new and session/prompt; every editor
                command resolves to MCP-A03's surface (agentic_core/mcp/server.py PlatformSurface: its tools and
                resources, no second registry) and runs through @admitted (agentic_core/interop/admit.py, the one
                admission order: STDIO_FACE).

No write tool, no shell, no file system, no terminal, no commerce, no approval and no model: nothing here issues a
token, connects outward or reaches a model. Importing this package imports nothing."""
