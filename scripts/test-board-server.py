import base64
import http.client
import importlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/feature-board/skills/feature-board/scripts"))
remote = importlib.import_module("board-server")
ORIGIN = "https://board.test"
PASSWORD = "a temporary test password"
AUTH = "Basic " + base64.b64encode(f"board:{PASSWORD}".encode()).decode()


class RemoteBoardTest(unittest.TestCase):
    def request(self, path, *, form=None, authorization=AUTH, origin=ORIGIN, events=False):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            headers = {"Host": "board.test", "Authorization": authorization}
            if origin:
                headers["Origin"] = origin
            connection.request("GET" if form is None else "POST", path,
                               None if form is None else urlencode(form), headers)
            response = connection.getresponse()
            return response.status, response.readline() if events else response.read()
        finally:
            connection.close()

    def start(self, name, branch="main"):
        status, body = self.request(f"/projects/{name}/start", form={
            "branch": branch, "executor": "codex", "workflow": "feature-flow",
        })
        self.assertEqual(status, 303, body)

    def close(self, name):
        if self.catalog.active(name):
            self.assertEqual(self.request(f"/projects/{name}/close", form={})[0], 303)
            deadline = time.monotonic() + 10
            while self.catalog.active(name) and time.monotonic() < deadline:
                time.sleep(0.1)
            self.assertIsNone(self.catalog.active(name))

    def test_register_clone_open_stream_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repositories = root / "git"
            for name in ("uno", "dos"):
                repo = repositories / name
                repo.mkdir(parents=True)
                for args in (("init", "-b", "main"), ("-c", "user.name=Test", "-c", "user.email=test@example.com",
                              "commit", "--allow-empty", "-m", "Initial"), ("branch", "release/next")):
                    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
            rewrite = {"GIT_CONFIG_COUNT": "2",
                       "GIT_CONFIG_KEY_0": f"url.{repositories.as_uri()}/.insteadOf",
                       "GIT_CONFIG_VALUE_0": "https://git.test/",
                       "GIT_CONFIG_KEY_1": "protocol.file.allow", "GIT_CONFIG_VALUE_1": "always"}
            self.catalog = remote.Catalog(root / "state", {"feature-flow": WORKFLOW}, 1)
            with patch.dict(os.environ, rewrite), patch.object(remote.shutil, "which", return_value="codex"):
                with remote.ThreadingHTTPServer(("127.0.0.1", 0),
                                                remote.handler(self.catalog, ORIGIN, PASSWORD)) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertEqual(self.request("/", authorization="")[0], 401)
                        self.assertEqual(self.request("/projects", form={}, origin="https://another.test")[0], 403)
                        for name in ("uno", "dos"):
                            status, body = self.request("/projects", form={
                                "name": name, "remote": f"https://git.test/{name}",
                            })
                            self.assertEqual(status, 303, body)
                            self.assertFalse(self.catalog.checkouts(name))
                        self.start("uno", "release/next")
                        self.start("dos")
                        status, dashboard = self.request("/")
                        self.assertEqual(status, 200)
                        self.assertIn(b"/boards/uno/", dashboard)
                        self.assertIn(b"/boards/dos/", dashboard)
                        self.assertEqual(self.request("/boards/uno/api/state", authorization="")[0], 401)
                        status, page = self.request("/boards/uno/")
                        self.assertEqual(status, 200)
                        info = self.catalog.active("uno")
                        self.assertNotIn(info["token"].encode(), page)
                        with urlopen(remote.engine.board_url(info), timeout=5) as local:
                            self.assertEqual(local.read(), page)
                        self.assertFalse(remote.engine.alive({**info, "token": "stale"}))
                        self.assertEqual(self.request("/boards/uno/api/close", form={}, origin="null")[0], 403)
                        status, event = self.request("/boards/uno/api/events", events=True)
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(event.removeprefix(b"data: ")), json.loads(
                            self.request("/boards/uno/api/state")[1]))
                        self.assertEqual(self.request("/projects/uno/start", form={})[0], 409)
                        self.close("uno")
                        self.start("uno")
                        self.close("uno")
                        self.start("uno", "release/next")
                        self.assertEqual(len(self.catalog.checkouts("uno")), 2)
                        self.assertEqual(self.catalog.active("uno")["base"], "release/next")
                        self.assertEqual(self.catalog.active("dos")["base"], "main")
                    finally:
                        try:
                            for name in ("uno", "dos"):
                                self.close(name)
                        finally:
                            self.server.shutdown()
                            worker.join()


if __name__ == "__main__":
    WORKFLOW = Path(sys.argv.pop(1)).resolve()
    unittest.main()
