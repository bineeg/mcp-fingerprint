import json
from typing import Optional


class MCPProtocol:
    INIT = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "mcp-fingerprint", "version": "1.0"}
        }
    }

    INITIALIZED = {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
        "params": {}
    }

    TOOLS_REQUEST = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }

    @staticmethod
    def parse_sse_line(line: str) -> Optional[dict]:
        line = line.strip()
        if line.startswith("data:"):
            try:
                return json.loads(line[5:].strip())
            except Exception:
                pass
        return None
