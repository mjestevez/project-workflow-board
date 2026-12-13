import http.client
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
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
DEFAULT_SESSION = object()


class RemoteBoardTest(unittest.TestCase):
    def request(self, path, *, form=None, cookie=DEFAULT_SESSION, origin=ORIGIN, host="board.test", events=False,
                forwarded=None, upload=None, include_headers=False):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            headers = {"Host": host}
            cookie = self.cookie if cookie is DEFAULT_SESSION else cookie
            if cookie:
                headers["Cookie"] = cookie
            if form is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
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
            result = response.status, response.readline() if events else response.read()
            if include_headers:
                return (*result, dict(response.getheaders()))
            return result
        finally:
            connection.close()

    cookie = ""

    def login(self, username="board", password=PASSWORD, **kwargs):
        return self.request("/login", form={"username": username, "password": password}, cookie="",
                            include_headers=True, **kwargs)

    def sign_in(self, username="board", password=PASSWORD):
        status, _, headers = self.login(username, password)
        self.assertEqual(status, 303)
        self.cookie = headers["Set-Cookie"].split(";", 1)[0]

    @contextmanager
    def serving(self, catalog, **kwargs):
        with remote.ThreadingHTTPServer(("127.0.0.1", 0), remote.handler(
                catalog, [ORIGIN], kwargs.pop("password", PASSWORD), **kwargs)) as self.server:
            worker = threading.Thread(target=self.server.serve_forever)
            worker.start()
            try:
                yield
            finally:
                self.server.shutdown()
                worker.join()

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
            # Only main has a brief. The portal must inspect the selected branch after cloning.
            main = repositories / "uno"
            (main / "docs").mkdir()
            (main / "docs/build-brief.md").write_text("# Brief")
            subprocess.run(["git", "add", "docs/build-brief.md"], cwd=main, check=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                            "commit", "-m", "docs: add brief"], cwd=main, check=True, capture_output=True)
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
                        self.assertEqual(self.request("/", cookie="")[0], 200)
                        self.sign_in()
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
                        self.assertEqual(self.request("/boards/uno/api/state", cookie="")[0], 401)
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
                        self.assertTrue(event.startswith(b"data: "))
                        event_state = json.loads(event.removeprefix(b"data: "))
                        status, payload = self.request("/boards/uno/api/state")
                        self.assertEqual(status, 200)
                        api_state = json.loads(payload)
                        # The unsaved board conversation gets a clock-based ID on every snapshot.
                        for snapshot in (event_state, api_state):
                            self.assertRegex(snapshot["bot"].pop("id"), r"^\d{8}-\d{6}$")
                        self.assertEqual(event_state, api_state)
                        self.assertEqual(api_state["setup"], "build-brief")
                        self.assertEqual(self.request("/projects/uno/start", form={})[0], 409)
                        self.close("uno")
                        self.start("uno")
                        status, payload = self.request("/boards/uno/api/state")
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(payload)["setup"], "harness-starter")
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
                        self.assertFalse([path for path in self.catalog.root.iterdir() if path.name.startswith(".") and path.name != ".portal"])
                    finally:
                        try:
                            for name in ("uno", "dos"):
                                self.close(name)
                        finally:
                            self.server.shutdown()
                            worker.join()

    def test_OPE_004_local_create(self):
        with tempfile.TemporaryDirectory() as directory:
            self.catalog = remote.Catalog(Path(directory) / "state", {"feature-flow": WORKFLOW})
            with self.serving(self.catalog):
                self.sign_in()
                status, body = self.request("/projects", form={"name": "Nuevo", "origin": "local"})
                self.assertEqual(status, 303, body)
                config = self.catalog.config("nuevo")
                self.assertEqual(config["origin"], "local")
                checkout, = self.catalog.checkouts("nuevo")
                self.assertEqual((checkout / "README.md").read_text(), "# Nuevo\n")
                def git(*args):
                    return subprocess.check_output(["git", *args], cwd=checkout, text=True).strip()
                self.assertEqual(git("remote"), "")
                self.assertEqual(git("log", "-1", "--format=%s"), "Initial commit")
                self.assertEqual(config["branches"], [git("symbolic-ref", "--short", "HEAD")])
                page = self.request("/")[1]
                self.assertIn(b"Proyecto local", page)
                self.assertNotIn(b"/projects/nuevo/refresh", page)
                self.assertNotIn(b"Publicar tras integrar", page)

    def test_OPE_004_local_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            self.catalog = remote.Catalog(Path(directory) / "state", {"feature-flow": WORKFLOW})
            with self.serving(self.catalog):
                self.sign_in()
                self.assertEqual(self.request("/projects", form={"name": "Uno", "origin": "local"})[0], 303)
                checkout, = self.catalog.checkouts("uno")
                for name in ("", "../otro", "UNO"):
                    self.assertEqual(self.request("/projects", form={"name": name, "origin": "local"})[0], 409)
                self.assertEqual((checkout / "README.md").read_text(), "# Uno\n")
                self.assertEqual([name for name, _ in self.catalog.projects()], ["uno"])

    def test_OPE_004_local_failure_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            self.catalog = remote.Catalog(Path(directory) / "state", {"feature-flow": WORKFLOW})
            real_git = self.catalog.git
            real_mkdir = Path.mkdir
            with self.serving(self.catalog):
                self.sign_in()
                for failure in ("folder", "init", "commit"):
                    def git(*args, **kwargs):
                        if failure in args:
                            raise OSError("fallo inducido")
                        return real_git(*args, **kwargs)
                    def mkdir(path, *args, **kwargs):
                        if failure == "folder" and path.name == "initial":
                            raise OSError("fallo inducido")
                        return real_mkdir(path, *args, **kwargs)
                    with patch.object(self.catalog, "git", side_effect=git), patch.object(Path, "mkdir", mkdir):
                        self.assertEqual(self.request("/projects", form={"name": "Nuevo", "origin": "local"})[0], 409)
                    self.assertFalse(self.catalog.project("nuevo").exists())
                    self.assertEqual(list(self.catalog.projects()), [])
                self.assertEqual(self.request("/projects", form={"name": "Nuevo", "origin": "local"})[0], 303)

    def test_OPE_002_local_open(self):
        with tempfile.TemporaryDirectory() as directory:
            self.catalog = remote.Catalog(Path(directory) / "state", {"feature-flow": WORKFLOW})
            with patch.object(self.catalog.agents, "executable", return_value="codex"):
                with self.serving(self.catalog):
                    self.sign_in()
                    self.assertEqual(self.request("/projects", form={"name": "Nuevo", "origin": "local"})[0], 303)
                    branch = self.catalog.config("nuevo")["branch"]
                    form = {"branch": branch, "executor": "codex", "workflow": "feature-flow", "push": "on"}
                    self.assertEqual(self.request("/projects/nuevo/start", form=form)[0], 409)
                    self.assertEqual(self.request("/projects/nuevo/refresh", form={})[0], 409)
                    try:
                        with patch.object(self.catalog, "branches", side_effect=AssertionError("remote lookup")):
                            self.start("nuevo", branch)
                            self.close("nuevo")
                            self.start("nuevo", branch)
                        self.assertEqual(self.catalog.active("nuevo")["base"], branch)
                    finally:
                        self.close("nuevo")
                    checkout, = self.catalog.checkouts("nuevo")
                    self.assertEqual(subprocess.check_output(["git", "remote"], cwd=checkout, text=True), "")

    def test_OPE_003_agent_management_requires_authentication_and_same_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            agents = catalog.agents
            with patch.object(agents, "start") as start, patch.object(agents, "submit") as submit:
                with remote.ThreadingHTTPServer(("127.0.0.1", 0), remote.handler(catalog, [ORIGIN], PASSWORD)) as self.server:
                    worker = threading.Thread(target=self.server.serve_forever)
                    worker.start()
                    try:
                        self.assertEqual(self.request("/agents", cookie="")[0], 303)
                        self.sign_in()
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
                        self.sign_in()
                        self.assertIn(b'type="file"', self.request("/agents")[1])
                        self.assertEqual(self.request(route, upload=payload, cookie="")[0], 401)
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
                        self.assertEqual(self.request("/", cookie="")[0], allowed)
                        self.assertEqual(self.request("/", cookie="", host="board.local")[0], allowed)
                        self.assertEqual(self.request("/", cookie="", host="other.local")[0], 421)
                        if allowed == 200:
                            self.assertNotIn(b"portal.navegacion.cerrar-sesion", self.request("/", cookie="")[1])
                            self.assertEqual(self.request("/login", cookie="")[0], 404)
                            self.assertFalse((catalog.root / ".portal").exists())
                            with patch.object(catalog.agents, "start") as start:
                                self.assertEqual(self.request("/agents/codex/install", form={}, cookie="",
                                                              host="board.local", origin=ORIGIN)[0], 403)
                                start.assert_not_called()
                                self.assertEqual(self.request("/agents/codex/install", form={}, cookie="",
                                                              host="board.local", origin=origins[1])[0], 303)
                                start.assert_called_once()
                    finally:
                        self.server.shutdown()
                        worker.join()


    def test_OPE_003_wrong_passwords_lock_the_client_out_for_a_while(self):
        now = [1000.0]
        throttle = remote.Throttle(allowed=3, lockout=60, clock=lambda: now[0])
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            for proxies, forwarded in (((), None), (("127.0.0.1",), "198.51.100.7")):
                with self.serving(catalog, proxies=proxies, throttle=throttle):
                    for _ in range(5):
                        self.assertEqual(self.request("/", cookie="", forwarded=forwarded)[0], 200)
                    self.assertEqual(self.login(forwarded=forwarded)[0], 303)
                    for _ in range(3):
                        self.assertEqual(self.login(password="incorrect", forwarded=forwarded)[0], 401)
                    status, body, headers = self.login(forwarded=forwarded)
                    self.assertEqual(status, 429)
                    self.assertGreater(int(headers["Retry-After"]), 0)
                    self.assertIn(b'acceso.formulario.espera', body)
                    self.assertNotIn("Set-Cookie", headers)
                    if forwarded:
                        self.assertEqual(self.login(forwarded="203.0.113.9")[0], 303)
                    now[0] += 60
                    self.assertEqual(self.login(forwarded=forwarded)[0], 303)
                    for attempts in (2, 1):
                        for _ in range(attempts):
                            self.assertEqual(self.login(password="incorrect", forwarded=forwarded)[0], 401)
                        self.assertEqual(self.login(forwarded=forwarded)[0], 303)

    def test_OPE_003_form_and_cookie_protect_portal_and_board_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            with self.serving(catalog, username="operator"):
                status, body, headers = self.request("/", include_headers=True)
                self.assertEqual(status, 200)
                self.assertIn(b'acceso.formulario.titulo', body)
                self.assertNotIn("WWW-Authenticate", headers)
                for username, password in (("operator", "wrong-portal-credential"), ("board", PASSWORD)):
                    status, body, headers = self.login(username, password)
                    self.assertEqual(status, 401)
                    self.assertIn("Usuario o contraseña incorrectos.".encode(), body)
                    self.assertNotIn("Set-Cookie", headers)
                    self.assertNotIn(password.encode(), body)
                with patch.object(catalog, "active") as active, patch.object(catalog, "add") as add:
                    self.assertEqual(self.request("/boards/example/")[0], 303)
                    self.assertEqual(self.request("/boards/example/api/state")[0], 401)
                    self.assertEqual(self.request("/projects", form={})[0], 401)
                    active.assert_not_called()
                    add.assert_not_called()
                self.assertEqual(self.login("operator", origin="https://another.test")[0], 403)
                status, _, headers = self.login("operator")
                self.assertEqual(status, 303)
                self.assertEqual(headers["Location"], "/")
                cookie, *attributes = headers["Set-Cookie"].split("; ")
                self.assertRegex(cookie, r"^__Host-workflow-board=[A-Za-z0-9_-]{43}$")
                self.assertEqual(set(attributes), {"Path=/", "Secure", "HttpOnly", "SameSite=Lax", "Max-Age=2592000"})
                for route in ("/", "/agents"):
                    status, body = self.request(route, cookie=cookie)
                    self.assertEqual(status, 200)
                    self.assertIn(b"portal.navegacion.cerrar-sesion", body)
                    ids = [b'data-testid="portal.navegacion.cerrar-sesion"', b'data-testid="portal.navegacion"',
                           b'data-testid="portal.navegacion.tableros"', b'data-testid="portal.navegacion.agentes"']
                    self.assertEqual([body.index(item) for item in ids], sorted(body.index(item) for item in ids))
                    current = b'href="%s" data-testid="portal.navegacion.%s" aria-current=page' % (
                        (b"/", b"tableros") if route == "/" else (b"/agents", b"agentes"))
                    self.assertIn(current, body)

    def test_OPE_003_session_survives_restart_and_expires_at_30_days(self):
        now = [1000.0]
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            with self.serving(catalog, clock=lambda: now[0]):
                self.sign_in()
                cookie = self.cookie
            with self.serving(catalog, clock=lambda: now[0]):
                self.cookie = ""
                now[0] += remote.SESSION_LENGTH - 1
                self.assertNotIn(b"acceso.formulario.titulo", self.request("/", cookie=cookie)[1])
                now[0] += 1
                self.assertIn(b"acceso.formulario.titulo", self.request("/", cookie=cookie)[1])
                self.assertEqual(self.request("/boards/example/api/state", cookie=cookie)[0], 401)
                self.assertEqual(self.request("/projects", form={}, cookie=cookie)[0], 401)

    def test_OPE_005_mobile_icons_load_before_login_and_on_hosted_boards(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.serving(remote.Catalog(Path(directory), {})):
                status, login, headers = self.request("/login", include_headers=True)
                self.assertEqual(status, 200)
                policy = headers["Content-Security-Policy"]
                for rule in ("default-src 'none'", "img-src 'self' data:", "manifest-src 'self'"):
                    self.assertIn(rule, policy)
                for html in (login.decode(), remote.engine.board_html(hosted=True)):
                    self.assertIn('rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png"', html)
                    self.assertIn('rel="manifest" href="/manifest.webmanifest"', html)
                self.assertNotIn('rel="manifest"', remote.engine.board_html())
                status, body, headers = self.request("/manifest.webmanifest", include_headers=True)
                self.assertEqual((status, headers["Content-Type"]), (200, "application/manifest+json"))
                manifest = json.loads(body)
                self.assertEqual(manifest["start_url"], "/")
                icons = {icon["src"]: icon["sizes"] for icon in manifest["icons"]}
                self.assertEqual(icons, {"/workflow-192.png": "192x192", "/workflow-512.png": "512x512"})
                icons["/apple-touch-icon.png"] = "180x180"
                for path, size in icons.items():
                    status, png, headers = self.request(path, include_headers=True)
                    self.assertEqual((status, headers["Content-Type"]), (200, "image/png"))
                    self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual([int.from_bytes(png[i:i+4], "big") for i in (16, 20)],
                                     list(map(int, size.split("x"))))
                self.assertEqual(self.request("/workflow-192.png", host="other.test")[0], 421)
                self.assertEqual(self.request("/workflow-192.png", form={})[0], 401)
                self.assertEqual(self.request("/portal.css")[0], 401)

    def test_shared_visual_assets_are_embedded_in_both_views(self):
        for html in (remote.login_page(200), remote.engine.board_html()):
            self.assertEqual(html.count(remote.engine.ui_style()), 1)
            self.assertEqual(html.count(remote.engine.ui_icons()), 1)
            mark = remote.engine.brand_uri()
            self.assertIn(f'<link rel="icon" type="image/svg+xml" href="{mark}">', html)
            self.assertIn(f'<img class="brand-mark" src="{mark}" alt="">', html)
            self.assertNotIn('href="ui.css"', html)
            self.assertNotIn('class="btn', html)
            for name in re.findall(r'<use href="#(icon-[a-z]+)"', html):
                self.assertIn(f'id="{name}"', html)

    def test_OPE_003_logout_button_matches_close_board_style_with_aa_contrast_and_same_shape(self):
        css = remote.PORTAL_STYLE
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

        def rules(selector):
            found = {}
            for match in re.finditer(r"(?m)^([^{}@]+)\{([^{}]*)\}", css):
                if selector in [part.strip() for part in match.group(1).split(",")]:
                    for name, value in re.findall(r"([\w-]+)\s*:\s*([^;]+?)\s*(?:;|$)", match.group(2)):
                        found[name] = value
            return found

        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        red = re.search(r"--red:\s*(#[0-9a-fA-F]{6})", css).group(1)
        background = re.search(r"--bg:\s*(#[0-9a-fA-F]{6})", css).group(1)
        high, low = sorted((luminance(red), luminance(background)), reverse=True)
        self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)
        self.assertEqual(red, "#ff7890")

        resting = rules(".nav-logout")
        self.assertEqual(resting["color"], "var(--red)")
        self.assertEqual(resting["border-color"], "#ff789080")
        self.assertEqual(resting["background"], "transparent")
        for state in (".nav-logout:hover", ".nav-logout:focus-visible"):
            active = rules(state)
            self.assertEqual(active["color"], "var(--red)")
            self.assertEqual(active["background"], "transparent")
            self.assertEqual(active["border-color"], "var(--red)")
            self.assertEqual(active["box-shadow"], "0 0 12px #ff789059")
            self.assertNotIn("cyan", " ".join(active.values()))
            self.assertNotIn("panel", " ".join(active.values()))
        shape = {"padding", "width", "height", "margin", "position", "display", "gap", "border-radius", "border-width"}
        for selector in (".nav-logout", ".nav-logout:hover", ".nav-logout:focus-visible"):
            self.assertFalse(shape & set(rules(selector)), selector)

    def test_OPE_003_logout_and_credential_change_revoke_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            with self.serving(catalog):
                self.sign_in()
                first_cookie = self.cookie
                self.sign_in()
                another_cookie = self.cookie
                self.assertNotEqual(first_cookie, another_cookie)
                self.assertEqual(self.request("/logout", form={}, cookie=first_cookie,
                                              origin="https://another.test")[0], 403)
                self.assertNotIn(b"acceso.formulario.titulo", self.request("/", cookie=first_cookie)[1])
                status, _, headers = self.request("/logout", form={}, cookie=first_cookie, include_headers=True)
                self.assertEqual(status, 303)
                self.assertEqual(headers["Location"], "/login")
                self.assertIn("Max-Age=0", headers["Set-Cookie"])
                self.assertIn(b"acceso.formulario.titulo", self.request("/", cookie=first_cookie)[1])
                self.assertNotIn(b"acceso.formulario.titulo", self.request("/", cookie=another_cookie)[1])
            replacement = "a different temporary password"
            with self.serving(catalog, password=replacement):
                self.assertEqual(self.request("/projects", form={}, cookie=another_cookie)[0], 401)
                self.assertEqual(self.login()[0], 401)
                self.assertEqual(self.login(password=replacement)[0], 303)
            with self.serving(catalog):
                self.assertEqual(self.request("/boards/example/api/state", cookie=another_cookie)[0], 401)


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
    import gate_report
    gate_report.main()
