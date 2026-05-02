import socket
from typing import List, Optional

from .colors import Colors
from .logger import Logger
from .tool_enumerator import ToolEnumerator
from .transport_tester import TransportTester
from .result_printer import ResultPrinter


def load_wordlist(path: str) -> List[str]:
    """Load paths from a wordlist file. Exits with an error if the file is missing or empty."""
    try:
        with open(path) as f:
            paths = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
        if paths:
            return paths
        raise ValueError("wordlist is empty")
    except Exception as e:
        print(f"[✗] Cannot load wordlist '{path}': {e}")
        raise SystemExit(1)


class MCPScanner:
    def __init__(self, host: str, port: Optional[int] = None, timeout: int = 5, quiet: bool = False,
                 no_color: bool = False, list_tools: bool = False, debug: bool = False,
                 paths: Optional[List[str]] = None):
        self.host = self._clean_host(host)
        self.port = port

        if no_color:
            Colors.disable()

        self.logger = Logger(quiet)
        self.paths = paths
        self.tester = TransportTester(self.host, port, timeout, self.logger)
        self.enumerator = ToolEnumerator(timeout, self.logger, debug)
        self.printer = ResultPrinter(self.logger, list_tools, self.enumerator, debug)
        self.results: List[dict] = []

    @staticmethod
    def _clean_host(host: str) -> str:
        if "://" in host:
            return host.split("://")[1].split(":")[0]
        return host

    def _check_port(self) -> bool:
        if self.port is None:
            return True
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((self.host, self.port))
            sock.close()
            if result != 0:
                self.logger.log(f"Port {self.port} is NOT reachable!", "INFO")
                return False
            self.logger.log(f"Port {self.port} is reachable", "SUCCESS")
            return True
        except Exception as e:
            self.logger.log(f"Port check failed: {e}", "FAILED")
            return False

    async def _do_scan(self):
        if not self._check_port():
            return

        for path in self.paths:
            result = await self.tester.probe_path(path)
            if result:
                self.results.append(result)
                break

        if not self.results and self.port is not None:
            self.logger.log("Testing socket-based transports...", "INFO")
            result = await self.tester.test_raw_tcp()
            if result:
                self.results.append(result)

            for sock_path in ["/tmp/mcp.sock", "/var/run/mcp.sock", f"/tmp/mcp-{self.port}.sock"]:
                result = await self.tester.test_unix_socket(sock_path)
                if result:
                    self.results.append(result)
                    break

    async def scan(self):
        self.logger.banner()
        target = f"{self.host}:{self.port}" if self.port else self.host
        self.logger.log(f"Target: {target}", "INFO")
        await self._do_scan()
        await self.printer.print(self.results)

    async def scan_silent(self) -> List[dict]:
        """Scan without printing — used by range scanner."""
        await self._do_scan()
        return self.results
