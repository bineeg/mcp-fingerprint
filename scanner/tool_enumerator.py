import json
from typing import List, Optional, Tuple
from urllib.parse import urlparse, urljoin

import httpx

from .logger import Logger
from .protocol import MCPProtocol

# (tools, failure_reason) — failure_reason is None on success
Result = Tuple[List[dict], Optional[str]]


class ToolEnumerator:
    def __init__(self, timeout: int, logger: Logger, debug: bool = False):
        self.timeout = timeout
        self.logger = logger
        self.debug = debug

    def _dbg(self, msg: str):
        if self.debug:
            self.logger.log(msg, "WARN")

    async def get_tools(self, result: dict) -> Result:
        transport = result['transport'].lower()
        url = result['url'].split("?")[0]

        if "hybrid" in transport:
            self._dbg(f"Tool fetch: Hybrid SSE → {url}")
            return await self.get_via_hybrid_sse(url)

        if "sse" in transport:
            self._dbg(f"Tool fetch: Legacy SSE → {url}")
            return await self.get_via_legacy_sse(url)

        self._dbg(f"Tool fetch: HTTP POST → {url}")
        return await self.get_via_http(url)

    async def get_via_legacy_sse(self, sse_url: str) -> Result:
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                post_url = None
                event_type = None

                async with client.stream(
                    "GET", sse_url, headers={"Accept": "text/event-stream"}
                ) as sse:
                    if sse.status_code != 200:
                        self._dbg(f"  SSE stream → HTTP {sse.status_code}")
                        return [], f"SSE stream rejected with HTTP {sse.status_code}"

                    async for raw in sse.aiter_lines():
                        line = raw.strip()

                        if line.startswith("event:"):
                            event_type = line[6:].strip()

                        elif line.startswith("data:"):
                            data = line[5:].strip()

                            if event_type == "endpoint":
                                post_url = urljoin(sse_url, data)
                                self._dbg(f"  endpoint → {post_url}")

                                r = await client.post(
                                    post_url, json=MCPProtocol.INIT,
                                    headers={"Content-Type": "application/json"}
                                )
                                self._dbg(f"  initialize POST → {r.status_code}")

                            elif event_type == "message" and post_url:
                                try:
                                    msg = json.loads(data)
                                except Exception:
                                    event_type = None
                                    continue

                                msg_id = msg.get("id")
                                self._dbg(f"  message id={msg_id}: {data[:120]}")

                                if msg_id == MCPProtocol.INIT["id"] and "result" in msg:
                                    await client.post(
                                        post_url, json=MCPProtocol.INITIALIZED,
                                        headers={"Content-Type": "application/json"}
                                    )
                                    r = await client.post(
                                        post_url, json=MCPProtocol.TOOLS_REQUEST,
                                        headers={"Content-Type": "application/json"}
                                    )
                                    self._dbg(f"  tools/list POST → {r.status_code}")

                                elif msg_id == MCPProtocol.INIT["id"] and "error" in msg:
                                    return [], f"initialize rejected: {msg['error'].get('message', 'unknown error')}"

                                elif msg_id == MCPProtocol.TOOLS_REQUEST["id"] and "result" in msg:
                                    tools = msg.get("result", {}).get("tools", [])
                                    self._dbg(f"  got {len(tools)} tool(s)")
                                    return tools, None

                                elif msg_id == MCPProtocol.TOOLS_REQUEST["id"] and "error" in msg:
                                    return [], f"tools/list rejected: {msg['error'].get('message', 'unknown error')}"

                            event_type = None

                    if post_url is None:
                        return [], "no endpoint event received from SSE stream"

        except httpx.TimeoutException:
            return [], "connection timed out"
        except httpx.ConnectError:
            return [], "connection refused"
        except Exception as e:
            self._dbg(f"  error: {e}")
            return [], f"unexpected error: {e}"
        return [], "tools/list response not received"

    async def get_via_http(self, url: str) -> Result:
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                headers = {"Content-Type": "application/json"}

                init_r = await client.post(url, json=MCPProtocol.INIT, headers=headers)
                self._dbg(f"  initialize → HTTP {init_r.status_code}")
                if init_r.status_code not in (200, 202):
                    return [], f"initialize rejected with HTTP {init_r.status_code}"

                await client.post(url, json=MCPProtocol.INITIALIZED, headers=headers)

                r = await client.post(url, json=MCPProtocol.TOOLS_REQUEST, headers=headers)
                self._dbg(f"  tools/list → HTTP {r.status_code}: {r.text[:200]}")
                if r.status_code == 200:
                    return r.json().get("result", {}).get("tools", []), None
                return [], f"tools/list rejected with HTTP {r.status_code}"

        except httpx.TimeoutException:
            return [], "connection timed out"
        except httpx.ConnectError:
            return [], "connection refused"
        except Exception as e:
            self._dbg(f"  error: {e}")
            return [], f"unexpected error: {e}"

    async def get_via_hybrid_sse(self, url: str) -> Result:
        try:
            async with httpx.AsyncClient(verify=False, timeout=self.timeout) as client:
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream"
                }

                async with client.stream("POST", url, json=MCPProtocol.INIT, headers=headers) as r:
                    self._dbg(f"  initialize → HTTP {r.status_code}")
                    if r.status_code not in (200, 202):
                        return [], f"initialize rejected with HTTP {r.status_code}"
                    async for _ in r.aiter_lines():
                        break

                await client.post(url, json=MCPProtocol.INITIALIZED, headers=headers)

                async with client.stream("POST", url, json=MCPProtocol.TOOLS_REQUEST, headers=headers) as r:
                    self._dbg(f"  tools/list → HTTP {r.status_code}")
                    if r.status_code != 200:
                        return [], f"tools/list rejected with HTTP {r.status_code}"
                    async for line in r.aiter_lines():
                        data = MCPProtocol.parse_sse_line(line)
                        if data and "result" in data:
                            return data.get("result", {}).get("tools", []), None
                        if data and "error" in data:
                            return [], f"tools/list error: {data['error'].get('message', 'unknown error')}"

        except httpx.TimeoutException:
            return [], "connection timed out"
        except httpx.ConnectError:
            return [], "connection refused"
        except Exception as e:
            self._dbg(f"  error: {e}")
            return [], f"unexpected error: {e}"
        return [], "tools/list response not received"
