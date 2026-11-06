import os
import sys
from pathlib import Path

# Disable background workers and remote service init during test runs
os.environ["ENABLE_EMBEDDED_SEARCH_WORKER"] = "false"
os.environ["ENABLE_MEILISEARCH_AUTO_INIT"] = "false"

# Add backend directory to sys.path so tests can import backend modules directly
backend_dir = Path(__file__).resolve().parent.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

