#!/usr/bin/env python3
"""
MCP FINGERPRINT - Passive MCP Server Detection & Fingerprinting
Detects all standard MCP transports and optionally enumerates tools
"""
import asyncio
import argparse
import os
import sys

from scanner import MCPScanner, load_wordlist, scan_range

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_WORDLIST = os.path.join(_BASE_DIR, "wordlists.txt")


def parse_port(value: str):
    """Accept '8000', '8000-9000', or None. Returns (start, end) or (None, None)."""
    if value is None:
        return None, None
    if "-" in value:
        parts = value.split("-", 1)
        lo, hi = int(parts[0]), int(parts[1])
        if lo > hi:
            raise argparse.ArgumentTypeError(f"Invalid range: {value}")
        return lo, hi
    port = int(value)
    return port, port


async def main():
    parser = argparse.ArgumentParser(
        description="MCP FINGERPRINT - Passive MCP Server Detection & Fingerprinting",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  mcp-scan --host target.com
  mcp-scan --host 127.0.0.1 --port 8000
  mcp-scan --host 127.0.0.1 --port 8000-9000
  mcp-scan --host 127.0.0.1 --port 8000-9000 --concurrency 20
  mcp-scan --host 127.0.0.1 --port 8000 --list-tools
  mcp-scan --host 127.0.0.1 --port 8000 --list-tools --debug
  mcp-scan --host target.com --no-color -q
        """
    )

    parser.add_argument("--host", required=True, help="Target host")
    parser.add_argument("--port", default=None, help="Port or range (e.g. 8000 or 8000-9000). Optional.")
    parser.add_argument("--timeout", type=int, default=5, help="Timeout in seconds (default: 5)")
    parser.add_argument("-q", "--quiet", action="store_true", help="Quiet mode - only show hits")
    parser.add_argument("--list-tools", action="store_true", help="List available tools if server found")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    parser.add_argument("--debug", action="store_true", help="Show raw tool enumeration responses")
    parser.add_argument("--concurrency", type=int, default=10,
                        help="Concurrent port scans for range mode (default: 10)")
    parser.add_argument("--wordlist", default=_DEFAULT_WORDLIST,
                        help="Path wordlist file (default: wordlists.txt)")

    args = parser.parse_args()

    try:
        start, end = parse_port(args.port)
    except (ValueError, argparse.ArgumentTypeError) as e:
        print(f"[✗] Invalid --port value: {e}")
        sys.exit(1)

    paths = load_wordlist(args.wordlist)

    try:
        if start is None:
            scanner = MCPScanner(args.host, None, args.timeout, args.quiet,
                                  args.no_color, args.list_tools, args.debug, paths)
            await scanner.scan()
        elif start == end:
            scanner = MCPScanner(args.host, start, args.timeout, args.quiet,
                                  args.no_color, args.list_tools, args.debug, paths)
            await scanner.scan()
        else:
            await scan_range(args.host, start, end, args.timeout,
                             args.no_color, args.list_tools, args.debug,
                             args.concurrency, paths)
    except KeyboardInterrupt:
        print()
        print("[!] Interrupted")
        sys.exit(0)
    except Exception as e:
        print(f"[✗] Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
