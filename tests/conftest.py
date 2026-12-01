"""Pytest setup shared by all tests.

Windows (task 65, 25.11.2026): child Python processes write their stdout in the console code page
(cp1251) unless told otherwise, and «−», «✓», «→» then crash them or arrive garbled. Tests read
child output and files as UTF-8 explicitly; this makes the children write UTF-8 too.
No assertion is changed by this file.
"""
import os

os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
