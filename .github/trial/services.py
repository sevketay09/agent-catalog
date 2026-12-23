"""Synthetic stand-ins for a trial of the PR and release workflows: the rule-following fake
model of the tests, and a throwaway docket. Not for the real repository."""

import functools
import json
import os
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer

import httpx

sys.path[:0] = ["tests"]
import fake_model  # noqa: E402
from test_release import _approve_catalogs  # noqa: E402

fake_model.ThreadingHTTPServer = lambda address, handler: ThreadingHTTPServer(
    ("127.0.0.1", 18080), handler
)
keys = {
    os.environ["REGISTRY_API_KEY"]: {"actor": "ci", "roles": ["publisher"], "tenants": ["kartlar"]}
}
env = os.environ | {
    "DATABASE_URL": "postgresql://postgres:dev@127.0.0.1:55432/postgres",
    "REGISTRY_ENV_FILE": "",
    "REGISTRY_API_KEYS": json.dumps(keys),
    "REGISTRY_SIGNING_KEY": os.urandom(32).hex(),
    "EVAL_SIGNING_KEY_ID": "default",
    "EVAL_REQUIRE_ATTESTATION": "true",
}
docket = functools.partial(subprocess.Popen, env=env, cwd="/tmp")
assert docket([sys.executable, "-m", "agent_registry.cli", "init-db"]).wait() == 0
docket([sys.executable, "-m", "uvicorn", "agent_registry.api:app", "--port", "18081"])
headers = {"Authorization": f"Bearer {os.environ['REGISTRY_API_KEY']}"}
with fake_model.serve(), httpx.Client(base_url="http://127.0.0.1:18081", headers=headers) as client:
    while True:
        try:
            if client.get("/healthz").is_success:
                break
        except httpx.TransportError:
            time.sleep(0.2)
    _approve_catalogs(client)
    open("/tmp/trial-ready", "w").close()
    threading.Event().wait()
