import os
import sys
from pathlib import Path

# Disable background workers and remote service init during test runs
os.environ["ENABLE_EMBEDDED_SEARCH_WORKER"] = "false"
os.environ["ENABLE_EMBEDDED_RANKING_WORKER"] = "false"
os.environ["ENABLE_MEILISEARCH_AUTO_INIT"] = "false"
os.environ["TESTING"] = "true"
if "DATABASE_URL" not in os.environ or "markethub" in os.environ.get("DATABASE_URL", "").lower():
    if os.environ.get("ALLOW_OPERATIONAL_DB_TESTING") != "true":
        os.environ["DATABASE_URL"] = "sqlite:///./test_temp.db"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-32-characters-minimum"
os.environ["SECRET_KEY"] = "test-secret-key-32-characters-minimum"

# Add backend directory to sys.path so tests can import backend modules directly
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))
