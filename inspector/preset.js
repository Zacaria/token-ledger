// Opens the official MCP Inspector on this site's MCP server: Streamable HTTP,
// direct connection from the browser to /mcp (no Inspector proxy).
// The Inspector reads these localStorage keys when it starts.
localStorage.setItem("lastTransportType", "streamable-http")
localStorage.setItem("lastSseUrl", location.origin + "/mcp")
localStorage.setItem("lastConnectionType", "direct")
// The v1 notice asks people to upgrade their local install; it does not apply here.
localStorage.setItem("mcp-inspector-v1-deprecation-dismissed", "true")
