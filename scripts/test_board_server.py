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
from ipaddress import ip_network
from pathlib import Path
from unittest.mock import PropertyMock, patch
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/feature-board/skills/feature-board/scripts"))
remote = importlib.import_module("board-server")
ORIGIN = "https://board.test"
PASSWORD = "a temporary test password"
AUTH = "Basic " + base64.b64encode(f"board:{PASSWORD}".encode()).decode()


class RemoteBoardTest(unittest.TestCase):
    def request(self, path, *, form=None, authorization=AUTH, origin=ORIGIN, host="board.test", events=False,
                forwarded=None, upload=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            headers = {"Host": host, "Authorization": authorization}
            if forwarded:
                headers["X-Forwarded-For"] = forwarded
            if origin:
                headers["Origin"] = origin
            body = None if form is None else urlencode(form)
            if upload is not None:
                headers["Content-Type"] = "multipart/form-data; boundary=board-upload"
                body = (b'--board-upload\r\nContent-Disposition: form-data; name="config"; filename="opencode.json"\r\n'
                        b'Content-Type: application/json\r\n\r\n' + upload + b'\r\n--board-upload--\r\n')
            connection.request("GET" if body is None else "POST", path, body, headers)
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

    def test_OPE_002_OPE_003_register_clone_open_stream_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repositories = root / "git"
            for name in ("uno", "dos"):
                repo = repositories / name
                repo.mkdir(parents=True)
                for args in (("init", "-b", "main"), ("-c", "user.name=Test", "-c", "user.email=test@example.com",
                              "commit", "--allow-empty", "-m", "Initial"), ("branch", "release/next")):
                    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
            rewrite = {"GIT_CONFIG_COUNT": "3",
                       "GIT_CONFIG_KEY_0": f"url.{repositories.as_uri()}/.insteadOf",
                       "GIT_CONFIG_VALUE_0": "https://git.test/",
                       "GIT_CONFIG_KEY_1": "protocol.file.allow", "GIT_CONFIG_VALUE_1": "always",
                       "GIT_CONFIG_KEY_2": f"url.{repositories.as_uri()}/.insteadOf",
                       "GIT_CONFIG_VALUE_2": "ssh://git@git.test/"}
            self.catalog = remote.Catalog(root / "state", {"feature-flow": WORKFLOW})
            with patch.dict(os.environ, rewrite), patch.object(self.catalog.agents, "executable", return_value="codex"):
                with remote.ThreadingHTTPServer(("127.0.0.1", 0),
                                                remote.handler(self.catalog, [ORIGIN], PASSWORD)) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertEqual(self.request("/", authorization="")[0], 401)
                        self.assertEqual(self.request("/projects", form={}, origin="https://another.test")[0], 403)
                        for name, repo_url in (("Uno", "git@git.test:uno"), ("Dos", "git.test/dos")):
                            status, body = self.request("/projects", form={
                                "name": name, "remote": repo_url,
                            })
                            self.assertEqual(status, 303, body)
                            self.assertFalse(self.catalog.checkouts(name.lower()))
                        self.assertEqual(self.request("/projects", form={
                            "name": "UNO", "remote": "git.test/tres",
                        })[0], 409)
                        self.assertEqual(self.request("/projects", form={
                            "name": "Otro", "remote": "ssh://git@git.test/uno",
                        })[0], 409)
                        self.assertEqual(self.catalog.config("uno")["remote"], "ssh://git@git.test/uno")
                        self.assertEqual(self.catalog.config("dos")["remote"], "https://git.test/dos")
                        self.start("uno", "release/next")
                        self.start("dos")
                        status, dashboard = self.request("/")
                        self.assertEqual(status, 200)
                        self.assertIn(b"<h2>Uno</h2>", dashboard)
                        self.assertIn(b"<h2>Dos</h2>", dashboard)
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
                        # A project deletes only once its board is closed and its name is typed again.
                        self.assertEqual(self.request("/projects/dos/delete", form={"confirm": "Dos"})[0], 409)
                        self.close("dos")
                        self.assertEqual(self.request("/projects/dos/delete", form={"confirm": "dos"})[0], 409)
                        checkout = self.catalog.checkouts("dos")[0]
                        scratch = remote.engine.activity_dir(checkout)
                        self.assertIn(b"/projects/dos/delete", self.request("/")[1])
                        self.assertEqual(self.request("/projects/dos/delete", form={"confirm": "Dos"})[0], 303)
                        self.assertFalse(self.catalog.project("dos").exists())
                        self.assertFalse(scratch.exists())
                        self.assertNotIn(b"<h2>Dos</h2>", self.request("/")[1])
                        self.assertEqual([name for name, _ in self.catalog.projects()], ["uno"])
                        self.assertFalse([path for path in self.catalog.root.iterdir() if path.name.startswith(".")])
                    finally:
                        try:
                            for name in ("uno", "dos"):
                                self.close(name)
                        finally:
                            self.server.shutdown()
                            worker.join()

    def test_OPE_003_agent_management_requires_authentication_and_same_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            agents = catalog.agents
            with patch.object(agents, "start") as start, patch.object(agents, "submit") as submit:
                with remote.ThreadingHTTPServer(("127.0.0.1", 0), remote.handler(catalog, [ORIGIN], PASSWORD)) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertEqual(self.request("/agents", authorization="")[0], 401)
                        self.assertEqual(self.request("/agents/codex/install", form={}, origin="null")[0], 403)
                        self.assertEqual(self.request("/agents/other/install", form={})[0], 404)
                        start.assert_not_called()
                        for name in ("codex", "claude", "opencode"):
                            self.assertEqual(self.request(f"/agents/{name}/install", form={})[0], 303)
                            start.assert_called_with(name, "install", "", "")
                        self.assertEqual(self.request("/agents/opencode/login", form={
                            "provider": "anthropic", "method": "key",
                        })[0], 303)
                        start.assert_called_with("opencode", "login", "anthropic", "key")
                        status, body = self.request("/agents/opencode/submit", form={"value": "test-secret"})
                        self.assertEqual(status, 303)
                        self.assertNotIn(b"test-secret", body)
                        submit.assert_called_once_with("opencode", "test-secret")
                    finally:
                        self.server.shutdown()
                        worker.join()

    def test_OPE_003_opencode_config_upload_is_private_and_replaces_only_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            agents = catalog.agents
            route = "/agents/opencode/config"
            payload = b'{"model":"test/model","providers":{"test":{"settings":{"apiKey":"test-secret"}}}}'
            with patch.object(type(agents), "supported", new_callable=PropertyMock, return_value=True), \
                    patch.object(agents, "executable", side_effect=lambda name: name if name == "opencode" else None), \
                    patch.object(agents, "status", return_value=("2.4.4", "Sin credenciales guardadas")):
                with remote.ThreadingHTTPServer(("127.0.0.1", 0), remote.handler(catalog, [ORIGIN], PASSWORD)) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertIn(b'type="file"', self.request("/agents")[1])
                        self.assertEqual(self.request(route, upload=payload, authorization="")[0], 401)
                        self.assertEqual(self.request(route, upload=payload, origin="null")[0], 403)
                        self.assertFalse(agents.opencode_config.exists())
                        self.assertEqual(self.request(route, upload=payload)[0], 303)
                        self.assertEqual(json.loads(agents.opencode_config.read_bytes()), json.loads(payload))
                        if os.name == "posix":
                            self.assertEqual(agents.opencode_config.stat().st_mode & 0o777, 0o600)
                        self.assertEqual(agents.environment()["OPENCODE_CONFIG"], str(agents.opencode_config))
                        status, body = self.request("/agents")
                        self.assertEqual(status, 200)
                        self.assertIn("Configuración cargada".encode(), body)
                        self.assertNotIn(b"test-secret", body)
                        for invalid in (b"[]", b'{"apiKey":"test-secret",}', b'{"invalid":NaN}'):
                            status, body = self.request(route, upload=invalid)
                            self.assertEqual(status, 409)
                            self.assertNotIn(b"test-secret", body)
                        self.assertEqual(json.loads(agents.opencode_config.read_bytes()), json.loads(payload))
                        self.assertEqual(self.request(route, upload=b'{"model":"test/replacement"}')[0], 303)
                        self.assertEqual(json.loads(agents.opencode_config.read_bytes()), {"model": "test/replacement"})
                    finally:
                        self.server.shutdown()
                        worker.join()

    def test_TECH_passwordless_lan_limits_source_and_matches_origin_to_host(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            origins = [ORIGIN, "https://board.local"]
            for cidr, allowed in (("127.0.0.0/8", 200), ("192.0.2.0/24", 403)):
                server_handler = remote.handler(catalog, origins, "", ip_network(cidr))
                with remote.ThreadingHTTPServer(("127.0.0.1", 0), server_handler) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertEqual(self.request("/", authorization="")[0], allowed)
                        self.assertEqual(self.request("/", authorization="", host="board.local")[0], allowed)
                        self.assertEqual(self.request("/", authorization="", host="other.local")[0], 421)
                        if allowed == 200:
                            with patch.object(catalog.agents, "start") as start:
                                self.assertEqual(self.request("/agents/codex/install", form={}, authorization="",
                                                              host="board.local", origin=ORIGIN)[0], 403)
                                start.assert_not_called()
                                self.assertEqual(self.request("/agents/codex/install", form={}, authorization="",
                                                              host="board.local", origin=origins[1])[0], 303)
                                start.assert_called_once()
                    finally:
                        self.server.shutdown()
                        worker.join()


    def test_OPE_003_wrong_passwords_lock_the_client_out_for_a_while(self):
        now = [1000.0]
        throttle = remote.Throttle(allowed=3, lockout=60, clock=lambda: now[0])
        wrong = "Basic " + base64.b64encode(b"board:not the password").decode()
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            for proxies, forwarded in (((), None), (("127.0.0.1",), "198.51.100.7")):
                throttle.failures.clear()
                server_handler = remote.handler(catalog, [ORIGIN], PASSWORD, proxies=proxies, throttle=throttle)
                with remote.ThreadingHTTPServer(("127.0.0.1", 0), server_handler) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        ask = lambda auth=AUTH, client=forwarded: self.request("/", authorization=auth, forwarded=client)
                        # A browser's first request carries no password: it never counts as a failure.
                        for _ in range(5):
                            self.assertEqual(ask("")[0], 401)
                        self.assertEqual(ask()[0], 200)
                        for _ in range(3):
                            self.assertEqual(ask(wrong)[0], 401)
                        # Locked out: even the right password waits.
                        self.assertEqual(ask()[0], 429)
                        if forwarded:
                            # Another client behind the same proxy is not locked out, and a client cannot pick
                            # its address: the proxy's own entry, the last one, is the one that counts.
                            self.assertEqual(ask(client="203.0.113.9")[0], 200)
                            self.assertEqual(ask(client="203.0.113.9, " + forwarded)[0], 429)
                        now[0] += 61
                        self.assertEqual(ask()[0], 200)
                        # A success clears the count.
                        for _ in range(2):
                            ask(wrong)
                        self.assertEqual(ask()[0], 200)
                        self.assertEqual(ask(wrong)[0], 401)
                        self.assertEqual(ask()[0], 200)
                    finally:
                        self.server.shutdown()
                        worker.join()


class AgentCommandsTest(unittest.TestCase):
    def test_TECH_opencode_status_reads_a_version_with_v_prefix(self):
        tools = remote.agent_tools
        with tempfile.TemporaryDirectory() as directory:
            agents = tools.Agents(Path(directory))
            version = subprocess.CompletedProcess([], 0, stdout="opencode v2.4.4\n")
            credentials = subprocess.CompletedProcess([], 0, stdout="[]")
            with patch.object(tools.Agents, "supported", new_callable=PropertyMock, return_value=True), \
                    patch.object(agents, "executable", return_value="opencode"), \
                    patch.object(agents, "probe", side_effect=[version, credentials]):
                self.assertEqual(agents.status("opencode"), ("2.4.4", "Sin credenciales guardadas"))

    def test_TECH_commands_use_fixed_packages_and_provider_identifiers(self):
        tools = remote.agent_tools
        with tempfile.TemporaryDirectory() as directory, patch.object(tools.Agents, "supported", new_callable=PropertyMock,
                                                                      return_value=True):
            root = Path(directory)
            for name, package in tools.PACKAGES.items():
                agents = tools.Agents(root)
                with patch.object(agents, "run") as run, patch.object(
                    agents, "executable", side_effect=lambda command: "npm" if command == "npm" else None,
                ):
                    agents.start(name, "install")
                    agents.shutdown()
                    self.assertEqual(run.call_args.args[1][-1], package)
                    self.assertEqual(run.call_args.args[1][:5], ["npm", "install", "--global", "--prefix", str(agents.prefix)])
            for name, command in {
                "codex": ["login", "--device-auth"],
                "claude": ["auth", "login"],
                "opencode": ["auth", "login", "anthropic", "--method", "key", "--standalone"],
            }.items():
                agents = tools.Agents(root)
                with patch.object(agents, "run") as run, patch.object(agents, "executable", return_value=name):
                    if name == "opencode":
                        with self.assertRaises(ValueError):
                            agents.start(name, "login", "--help", "key")
                    agents.start(name, "login", "anthropic", "key")
                    agents.shutdown()
                    self.assertEqual(run.call_args.args[1], [name, *command])

    def test_TECH_challenge_exposes_authorization_but_ignores_output_after_secret_submission(self):
        tools = remote.agent_tools
        agents = tools.Agents(Path("."))
        job = tools.Job("codex", "login")
        agents.challenge(job, "https://example.test and https://auth.openai.com/codex/device\nAB12-C3D4")
        self.assertEqual(job.link, "https://auth.openai.com/codex/device")
        self.assertEqual(job.code, "AB12-C3D4")
        job.sent = True
        agents.challenge(job, "https://example.test/MY-SECRET\nAB12-SECR")
        self.assertEqual(job.code, "AB12-C3D4")
        claude = tools.Job("claude", "login")
        agents.challenge(claude, "https://claude.ai/oauth/authorize?code=false\n"
                                 "https://claude.com/cai/oauth/authorize?code=true")
        self.assertEqual(claude.link, "https://claude.com/cai/oauth/authorize?code=true")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux pseudo-terminal")
    def test_TECH_login_process_accepts_browser_response(self):
        tools = remote.agent_tools
        with tempfile.TemporaryDirectory() as directory:
            agents = tools.Agents(Path(directory))
            agents.prefix.mkdir()
            agents.job = tools.Job("claude", "login")
            command = [sys.executable, "-c",
                       "print('https://claude.ai/oauth/authorize', flush=True); "
                       "assert input() == 'fake-response'"]
            agents.worker = threading.Thread(target=agents.run, args=(agents.job, command))
            agents.worker.start()
            try:
                deadline = time.monotonic() + 5
                while not agents.view()[3] and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertEqual(agents.view()[3], "https://claude.ai/oauth/authorize")
                agents.submit("claude", "fake-response")
                agents.worker.join(timeout=5)
                self.assertEqual(agents.view()[2:], ("done", "", "", False))
            finally:
                agents.shutdown()


if __name__ == "__main__":
    WORKFLOW = Path(sys.argv.pop(1)).resolve()
    unittest.main()
