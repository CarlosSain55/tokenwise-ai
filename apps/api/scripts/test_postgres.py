"""Run the whole API test suite against a real, temporary PostgreSQL.

Uses `pgserver` (PostgreSQL binaries installed with pip, no system install needed):
    pip install pgserver
    python scripts/test_postgres.py            # extra args are passed to pytest
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import pgserver
except ImportError:
    sys.exit("Install it first:  pip install pgserver")

API_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    server = pgserver.get_server(tempfile.mkdtemp(prefix="tokenwise-pg-"), cleanup_mode="stop")
    server.psql("CREATE DATABASE tokenwise_test;")
    uri = server.get_uri("tokenwise_test")
    print(f"PostgreSQL ready: {uri}", flush=True)
    env = {**os.environ, "TEST_DATABASE_URL": uri}
    return subprocess.call([sys.executable, "-m", "pytest", *sys.argv[1:]], cwd=API_ROOT, env=env)


if __name__ == "__main__":
    sys.exit(main())
