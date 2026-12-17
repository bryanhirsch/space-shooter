"""The game must use only the standard library and never touch the network."""

import ast
import sys
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "space_shooter"

NETWORKING = {
    "_socket", "_ssl", "asyncio", "ftplib", "http", "imaplib", "poplib",
    "smtplib", "socket", "socketserver", "ssl", "urllib", "webbrowser",
    "wsgiref", "xmlrpc",
}


def forbidden_imports(source):
    """Return the imported modules that the game isn't allowed to use."""
    modules = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            modules.append(node.module)
    allowed = (sys.stdlib_module_names - NETWORKING) | {PACKAGE.name}
    return [name for name in modules if name.partition(".")[0] not in allowed]


class ImportsTest(unittest.TestCase):
    def test_package_imports_are_allowed(self):
        files = sorted(PACKAGE.rglob("*.py"))
        self.assertTrue(files, "no modules found to check")
        for path in files:
            with self.subTest(path.relative_to(PACKAGE.parent)):
                self.assertEqual(forbidden_imports(path.read_text("utf-8")), [])

    def test_scan_catches_forbidden_imports(self):
        for source in (
            "import requests",
            "import os, numpy.linalg",
            "from pygame import display",
            "import socket",
            "from urllib.request import urlopen",
            "def later():\n    import http.client",
        ):
            with self.subTest(source):
                self.assertEqual(len(forbidden_imports(source)), 1)

    def test_scan_accepts_allowed_imports(self):
        source = "import os.path\nfrom . import terminal\nfrom space_shooter import game"
        self.assertEqual(forbidden_imports(source), [])


if __name__ == "__main__":
    unittest.main()
