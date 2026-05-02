import asyncio
import json
import os
from typing import Optional

import httpx

from .logger import Logger
from .protocol import MCPProtocol


class TransportTester:
    def __init__(self, host: str, port: Optional[int], timeout: int, logger: Logger):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.logger = logger
        self.base_url = f"http://{host}:{port}" if port else f"http://{host}"

    async def test_sse_standard(self, url: str) -> Optional[dict]:
        self.logger.log("Testing SSE (GET)...", "TEST")
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                async with client.stream(
                    "GET", url,
                    headers={"Accept": "text/event-stream"}
                ) as r:
                    if r.status_code == 200 and "event-stream" in r.headers.get("content-type", ""):
                        self.logger.log("SSE detected", "SUCCESS")
                        return {
                            "transport": "SSE (Server-Sent Events)",
                            "layer": "HTTP (L7)",
                            "bidirectional": "Asymmetric",
                            "proxy_friendly": "Yes",
                            "url": url,
                            "server": "unknown"
                        }
        except Exception:
            pass
        return None

    async def test_http_post(self, url: str) -> Optional[dict]:
        self.logger.log("Testing HTTP POST...", "TEST")
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                r = await client.post(
                    url,
                    json=MCPProtocol.INIT,
                    headers={"Content-Type": "application/json"}
                )
                if r.status_code in (200, 202):
                    try:
                        data = r.json()
                        if "result" in data:
                            server = data.get("result", {}).get("serverInfo", {}).get("name", "unknown")
                            self.logger.log("HTTP POST detected", "SUCCESS")
                            return {
                                "transport": "HTTP POST (Streamable HTTP)",
                                "layer": "HTTP (L7)",
                                "bidirectional": "Asymmetric",
                                "proxy_friendly": "Yes",
                                "url": url,
                                "server": server
                            }
                    except Exception:
                        pass
        except Exception:
            pass
        return None

    async def test_hybrid_sse(self, url: str) -> Optional[dict]:
        self.logger.log("Testing Hybrid SSE...", "TEST")
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                async with client.stream(
                    "POST", url,
                    json=MCPProtocol.INIT,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"
                    }
                ) as r:
                    if r.status_code == 200:
                        async for line in r.aiter_lines():
                            if not line.strip():
                                continue
                            data = MCPProtocol.parse_sse_line(line)
                            if data and "result" in data:
                                server = data.get("result", {}).get("serverInfo", {}).get("name", "unknown")
                                self.logger.log("Hybrid SSE detected", "SUCCESS")
                                return {
                                    "transport": "Hybrid SSE (POST with streaming)",
                                    "layer": "HTTP (L7)",
                                    "bidirectional": "Asymmetric",
                                    "proxy_friendly": "Yes",
                                    "url": url,
                                    "server": server
                                }
        except Exception:
            pass
        return None

    async def test_websocket(self, url: str) -> Optional[dict]:
        self.logger.log("Testing WebSocket...", "TEST")
        try:
            import websockets
            ws_url = url.replace("http://", "ws://").replace("https://", "wss://")
            async with websockets.connect(ws_url, ping_interval=None) as ws:
                await ws.send(json.dumps(MCPProtocol.INIT))
                response = await asyncio.wait_for(ws.recv(), timeout=self.timeout)
                if json.loads(response).get("result"):
                    self.logger.log("WebSocket detected", "SUCCESS")
                    return {
                        "transport": "WebSocket",
                        "layer": "TCP (L4/L7)",
                        "bidirectional": "Full Duplex",
                        "proxy_friendly": "Yes",
                        "url": ws_url,
                        "server": "unknown"
                    }
        except ImportError:
            pass
        except Exception:
            pass
        return None

    async def test_raw_tcp(self) -> Optional[dict]:
        self.logger.log("Testing Raw TCP Socket...", "TEST")
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout
            )
            writer.write((json.dumps(MCPProtocol.INIT) + "\n").encode())
            await writer.drain()
            response = await asyncio.wait_for(reader.readline(), timeout=self.timeout)
            data = json.loads(response.decode())
            writer.close()
            await writer.wait_closed()
            if "jsonrpc" in data:
                self.logger.log("Raw TCP Socket detected", "SUCCESS")
                return {
                    "transport": "Raw TCP Socket",
                    "layer": "TCP (L4)",
                    "bidirectional": "Full Duplex",
                    "proxy_friendly": "Via SOCKS",
                    "url": f"tcp://{self.host}:{self.port}",
                    "server": "unknown"
                }
        except Exception:
            pass
        return None

    async def test_unix_socket(self, socket_path: str) -> Optional[dict]:
        self.logger.log("Testing Unix Socket...", "TEST")
        if not os.path.exists(socket_path):
            return None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(socket_path),
                timeout=self.timeout
            )
            writer.write((json.dumps(MCPProtocol.INIT) + "\n").encode())
            await writer.drain()
            response = await asyncio.wait_for(reader.readline(), timeout=self.timeout)
            data = json.loads(response.decode())
            writer.close()
            await writer.wait_closed()
            if "jsonrpc" in data:
                self.logger.log("Unix Socket detected", "SUCCESS")
                return {
                    "transport": "Unix Socket",
                    "layer": "Local Filesystem",
                    "bidirectional": "Full Duplex",
                    "proxy_friendly": "N/A",
                    "url": f"unix://{socket_path}",
                    "server": "unknown"
                }
        except Exception:
            pass
        return None

    async def probe_path(self, path: str) -> Optional[dict]:
        url = self.base_url + path
        self.logger.log(f"\nTesting: {path}", "INFO")
        for tester in [self.test_hybrid_sse, self.test_sse_standard, self.test_http_post, self.test_websocket]:
            result = await tester(url)
            if result:
                result["path"] = path
                return result
        return None
