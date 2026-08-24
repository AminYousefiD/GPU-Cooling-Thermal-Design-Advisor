#!/usr/bin/env python3
"""Entry point. Run:  python run.py"""
from thermal_advisor.stages import run

if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("\n\n  Interrupted.\n")
