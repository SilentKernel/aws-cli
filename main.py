#!/usr/bin/env python3
"""
AWS ECS Container Shell Access Tool

A CLI tool for interactively exploring AWS ECS clusters and opening
shell sessions in running containers.

Usage:
    python main.py
"""

import sys

from dotenv import load_dotenv

# Load .env before importing modules that read env vars at import time.
load_dotenv()

from menu import run_menu  # noqa: E402
from ecs_client import _resolve_default_region  # noqa: E402


def main():
    """Main entry point for the application."""
    try:
        run_menu(region=_resolve_default_region())
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
