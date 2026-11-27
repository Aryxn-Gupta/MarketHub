"""MarketHub Application ASGI Entry Point (app.main alias).

Provides a canonical entry point for ASGI servers such as Uvicorn when invoked
as `uvicorn app.main:app` or `uvicorn app.main:app --reload`.
Re-exports the core FastAPI application instance and rate limiter from main.py.
"""

import os
import sys

# Ensure backend root directory is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

# Re-export FastAPI application and limiter from root main module
from main import app, limiter  # noqa: E402, F401

__all__ = ["app", "limiter"]
