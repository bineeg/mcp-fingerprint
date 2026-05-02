from .colors import Colors


class Logger:
    def __init__(self, quiet: bool = False):
        self.quiet = quiet

    def banner(self):
        width = 40
        line = "═" * width
        title = "MCP FINGERPRINT"
        print(f"{Colors.C}{Colors.BOLD}╔{line}╗{Colors.RST}")
        print(f"{Colors.C}{Colors.BOLD}║{Colors.RST}{Colors.G}{Colors.BOLD}{title.center(width)}{Colors.RST}{Colors.C}{Colors.BOLD}║{Colors.RST}")
        print(f"{Colors.C}{Colors.BOLD}╚{line}╝{Colors.RST}")
        print()

    def log(self, msg: str, level: str = "INFO"):
        if self.quiet and level in ("TEST", "INFO", "STEP"):
            return

        if level == "SUCCESS":
            prefix = f"{Colors.G}[✓]{Colors.RST}"
        elif level == "FOUND":
            prefix = f"{Colors.G}{Colors.BOLD}[FOUND]{Colors.RST}"
        elif level == "FAILED":
            prefix = f"{Colors.R}[✗]{Colors.RST}"
        elif level == "TEST":
            prefix = f"{Colors.C}[*]{Colors.RST}"
        elif level == "INFO":
            prefix = f"{Colors.B}[*]{Colors.RST}"
        elif level == "STEP":
            prefix = f"{Colors.C}→{Colors.RST}"
        elif level == "WARN":
            prefix = f"{Colors.Y}[!]{Colors.RST}"
        elif level == "TOOL":
            prefix = f"{Colors.Y}•{Colors.RST}"
        else:
            prefix = "[*]"

        print(f"{prefix} {msg}")
