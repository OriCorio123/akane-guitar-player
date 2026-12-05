"""
conftest.py – pytest configuration.

Adds the project root to sys.path so tests can import akane_guitar_player
regardless of how pytest is invoked.
"""
import sys
from pathlib import Path

# Insert project root (the directory containing akane_guitar_player/)
sys.path.insert(0, str(Path(__file__).parent))
