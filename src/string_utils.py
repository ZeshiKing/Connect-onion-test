#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
data_processor.py
A mid-level complexity module for testing auto-generated pytest suites.
Covers arithmetic, async I/O, context management, and error handling.
"""

import math
import asyncio
from pathlib import Path


class DataProcessor:
    """Processes numeric data and logs operations to file."""

    def __init__(self, logfile: str = "processor.log"):
        self.logfile = Path(logfile)
        self.memory = []
        self._log("Initialized processor")

    def _log(self, message: str):
        """Internal helper to write logs."""
        with self.logfile.open("a", encoding="utf-8") as f:
            f.write(message + "\n")

    def add(self, a, b):
        """Add two numbers (or strings if Python allows)."""
        result = a + b
        self.memory.append(result)
        self._log(f"add({a}, {b}) = {result}")
        return result

    def divide(self, a, b):
        """Divide a by b with safety checks."""
        if b == 0:
            self._log("divide by zero attempted")
            raise ValueError("Cannot divide by zero.")
        result = a / b
        self.memory.append(result)
        self._log(f"divide({a}, {b}) = {result}")
        return result

    def sqrt(self, x):
        """Return sqrt(x), raising ValueError on negative."""
        if x < 0:
            raise ValueError("Cannot take square root of negative number.")
        result = math.sqrt(x)
        self.memory.append(result)
        self._log(f"sqrt({x}) = {result}")
        return result

    def average(self):
        """Return average of stored memory."""
        if not self.memory:
            return None
        avg = sum(self.memory) / len(self.memory)
        self._log(f"average() = {avg}")
        return avg

    async def async_double(self, x):
        """Asynchronously double a value after short delay."""
        if not isinstance(x, (int, float)):
            raise TypeError("x must be numeric.")
        await asyncio.sleep(0.01)
        result = x * 2
        self._log(f"async_double({x}) = {result}")
        return result

    def clear_memory(self):
        """Clear stored memory and truncate log."""
        self.memory.clear()
        self._log("memory cleared")

    def __enter__(self):
        self._log("context enter")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type:
            self._log(f"Exception: {exc_value}")
        self._log("context exit")
        return False  # re-raise exceptions


def safe_read(filepath: str):
    """Read file content safely; return None if not found."""
    path = Path(filepath)
    try:
        with path.open("r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def normalize_data(values):
    """
    Normalize a list of numeric values to [0, 1].
    Raises TypeError if any non-numeric is found.
    """
    if not values:
        return []

    if not all(isinstance(v, (int, float)) for v in values):
        raise TypeError("All elements must be numeric.")

    min_v, max_v = min(values), max(values)
    if min_v == max_v:
        return [0.5 for _ in values]

    return [(v - min_v) / (max_v - min_v) for v in values]