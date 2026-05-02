import asyncio
from typing import List, Optional, Tuple

from .colors import Colors
from .logger import Logger
from .result_printer import ResultPrinter
from .tool_enumerator import ToolEnumerator
from .scanner import MCPScanner


async def scan_range(
    host: str,
    start: int,
    end: int,
    timeout: int = 5,
    no_color: bool = False,
    list_tools: bool = False,
    debug: bool = False,
    concurrency: int = 10,
    paths: List[str] = None,
):
    if no_color:
        Colors.disable()

    logger = Logger(quiet=False)
    logger.banner()

    total = end - start + 1
    logger.log(f"Target  : {host}", "INFO")
    logger.log(f"Range   : {start}–{end}  ({total} ports)", "INFO")
    logger.log(f"Workers : {concurrency}", "INFO")
    print()

    sem = asyncio.Semaphore(concurrency)
    found: List[Tuple[int, list]] = []

    async def scan_port(port: int):
        async with sem:
            scanner = MCPScanner(
                host, port, timeout,
                quiet=True, no_color=no_color,
                list_tools=list_tools, debug=debug, paths=paths,
            )
            results = await scanner.scan_silent()
            if results:
                found.append((port, results))
                logger.log(f"Port {port:<6} — {results[0]['transport']}", "FOUND")

    await asyncio.gather(*[scan_port(p) for p in range(start, end + 1)])

    print()
    if not found:
        logger.log(f"No MCP servers found in {start}–{end}", "FAILED")
        return

    logger.log(f"Found {len(found)} MCP server(s)", "SUCCESS")
    print()

    enumerator = ToolEnumerator(timeout, logger, debug)
    printer = ResultPrinter(logger, list_tools, enumerator, debug)
    for _, results in sorted(found):
        await printer.print(results)
