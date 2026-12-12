"""Glue between T3 Code, Leaf and nvim: review a thread's changes and send comments back.

Everything OS-shaped lives behind small backends (terminals.py, wms.py, update.py,
tools.py) chosen from ~/.config/review-bridge/config.ini or by what's installed.
"""
from __future__ import annotations

import os

REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
