#!/usr/bin/env python3
"""Recompute both papers' tables, figures and quoted numbers.  Python 3.9+, standard library only, no model calls."""
import subprocess, sys
from pathlib import Path

codes = [subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parent / d / "analyze.py")]).returncode for d in ("proactive_contact", "cross_session")]
sys.exit(any(codes))
