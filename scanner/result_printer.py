from typing import List

from .colors import Colors
from .logger import Logger
from .tool_enumerator import ToolEnumerator


class ResultPrinter:
    def __init__(self, logger: Logger, list_tools: bool, enumerator: ToolEnumerator, debug: bool = False):
        self.logger = logger
        self.list_tools = list_tools
        self.enumerator = enumerator
        self.debug = debug

    def _row(self, label: str, value: str) -> str:
        return f"  {Colors.C}{label:<14}{Colors.RST} : {value}"

    async def print(self, results: List[dict]):
        print()
        if not results:
            self.logger.log("NO MCP SERVERS DISCOVERED", "FAILED")
            self.logger.log("Tested: SSE, HTTP POST, Hybrid SSE, WebSocket, Raw TCP, Unix Socket", "INFO")
            return

        self.logger.log(f"DISCOVERED {len(results)} MCP SERVER(S)!", "FOUND")
        print()

        for i, r in enumerate(results, 1):
            print(f"{Colors.BOLD}{Colors.G}[MCP-{i}]{Colors.RST}")
            print(self._row("URL", r['url']))
            print(self._row("Transport", r['transport']))
            print(self._row("Layer", r['layer']))
            print(self._row("Bidirectional", r['bidirectional']))
            print(self._row("Proxy Friendly", r['proxy_friendly']))

            if r.get('server') and r['server'] != "unknown":
                print(self._row("Server", r['server']))

            if self.list_tools:
                print(f"\n  {Colors.BOLD}Tools:{Colors.RST}")
                tools, failure = await self.enumerator.get_tools(r)

                if tools:
                    for j, tool in enumerate(tools, 1):
                        name = tool.get('name', 'unknown')
                        desc = tool.get('description', 'No description').split('\n')[0][:80]
                        print(f"    {Colors.Y}[{j}]{Colors.RST} {Colors.BOLD}{name}{Colors.RST}")
                        print(f"        {desc}")
                elif failure:
                    self.logger.log(f"Tool extraction failed — {failure}", "WARN")
                    if not self.debug:
                        self.logger.log("Try running with --debug for more details", "INFO")
                else:
                    self.logger.log("Server exposes no tools", "INFO")

            print()
