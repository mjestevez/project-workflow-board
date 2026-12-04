"""Host private workflow boards behind a single HTTPS entry point."""

import argparse
import base64
import binascii
import hashlib
import http.client
import importlib
from ipaddress import ip_address, ip_network
import os
import re
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
from contextlib import closing
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


engine = importlib.import_module("feature-board")
agent_tools = importlib.import_module("board-agents")
EXECUTORS = tuple(agent_tools.PACKAGES)
PROJECT = r"[a-z0-9][a-z0-9-]{0,62}"
MAX_BODY = 128 * 1024


def repository_url(value):
    value = value.strip()
    if "://" not in value:
        scp = re.fullmatch(r"([a-zA-Z0-9_-]+@[a-zA-Z0-9][a-zA-Z0-9.-]*):/?([^/].*)", value)
        if scp:
            value = f"ssh://{scp[1]}/{scp[2]}"
        elif re.fullmatch(r"(?:[a-zA-Z0-9-]+\.)+[a-zA-Z0-9-]+(?::[0-9]+)?/.+", value):
            value = f"https://{value}"
    url = urlsplit(value)
    if (re.search(r"[\s\\]", value) or url.scheme not in ("https", "ssh")
            or not url.hostname or url.hostname.startswith("-") or url.password is not None
            or (url.scheme == "https" and url.username is not None)
            or url.query or url.fragment or not url.path.startswith("/") or url.path == "/"):
        raise ValueError("Introduce una dirección HTTPS o SSH de Git sin contraseña, token ni parámetros.")
    return value


def options(values, selected=""):
    return "".join(
        f'<option value="{escape(value)}"{" selected" if value == selected else ""}>{escape(value)}</option>'
        for value in values
    )


class Catalog:
    def __init__(self, root, workflows, jobs):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.workflows = workflows
        self.jobs = jobs
        self.lock = threading.RLock()
        self.agents = agent_tools.Agents(self.root)

    def project(self, name):
        if not re.fullmatch(PROJECT, name):
            raise ValueError("El nombre admite letras minúsculas, números y guiones.")
        return self.root / name

    def git(self, *args, cwd=None):
        return engine.command("git", *args, cwd=cwd or self.root, timeout=300,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})

    def branches(self, remote):
        refs = self.git("ls-remote", "--heads", "--", remote)
        return sorted(line.split("\trefs/heads/", 1)[1] for line in refs.splitlines())

    def add(self, name, remote):
        if not re.fullmatch(PROJECT, name, re.IGNORECASE | re.ASCII):
            raise ValueError("El nombre admite letras, números y guiones.")
        folder = self.project(name.lower())
        remote = repository_url(remote)
        with self.lock:
            if folder.exists():
                raise ValueError("Ya existe un proyecto con ese nombre.")
            if any(config["remote"] == remote for _, config in self.projects()):
                raise ValueError("Ya existe un proyecto con esa URL.")
            branches = self.branches(remote)
            with tempfile.TemporaryDirectory(dir=self.root) as temporary:
                staged = Path(temporary) / "project"
                staged.mkdir()
                engine.write_json(staged / "project.json", {"name": name, "remote": remote, "branches": branches})
                staged.rename(folder)

    def config(self, name):
        config = engine.read_json(self.project(name) / "project.json")
        if config is None:
            raise ValueError("No existe el proyecto.")
        return config

    def projects(self):
        for folder in sorted(self.root.iterdir()):
            if folder.is_dir() and re.fullmatch(PROJECT, folder.name):
                config = engine.read_json(folder / "project.json")
                if config is not None:
                    yield folder.name, config

    def refresh(self, name):
        with self.lock:
            config = self.config(name)
            config["branches"] = self.branches(config["remote"])
            engine.write_json(self.project(name) / "project.json", config)

    def checkouts(self, name):
        return sorted(self.project(name).glob("branch-*/checkout"))

    def active(self, name):
        for checkout in self.checkouts(name):
            info = engine.read_json(checkout / ".git" / "project-workflow-board" / "board.json")
            if info and info.get("root") == str(checkout) and engine.alive(info):
                return info
        return None

    def start(self, name, branch, executor, workflow, push):
        with self.lock:
            config = self.config(name)
            if self.active(name):
                raise ValueError("Cierra el tablero activo antes de abrir otro para este proyecto.")
            if executor not in EXECUTORS or not self.agents.available(executor):
                raise ValueError("El ejecutor no está disponible. Comprueba su estado en Agentes.")
            if workflow not in self.workflows:
                raise ValueError("Elige un workflow instalado.")
            key = hashlib.sha256(branch.encode()).hexdigest()
            workspace = self.project(name) / f"branch-{key}"
            checkout = workspace / "checkout"
            if not checkout.is_dir():
                if branch not in config["branches"]:
                    raise ValueError("Elige una rama del catálogo.")
                with tempfile.TemporaryDirectory(dir=self.project(name)) as temporary:
                    staged = Path(temporary) / "workspace"
                    staged.mkdir()
                    self.git("clone", "--branch", branch, "--", config["remote"], str(staged / "checkout"))
                    staged.rename(workspace)
            else:
                self.git("fetch", "origin", f"refs/heads/{branch}", cwd=checkout)
                self.git("merge", "--ff-only", "FETCH_HEAD", cwd=checkout)
            args = ["--base", branch, "--executor", executor, "--workflow", str(self.workflows[workflow]),
                    "--jobs", str(self.jobs)]
            if push:
                args.append("--push")
            engine.command(sys.executable, "-B", str(engine.SCRIPT), *args, "open", cwd=checkout,
                           timeout=30, env=self.agents.environment())
            config.update(branch=branch, executor=executor, workflow=workflow, push=push)
            engine.write_json(self.project(name) / "project.json", config)


def dashboard(catalog):
    installed = [executor for executor in EXECUTORS if catalog.agents.available(executor)]
    cards = []
    for name, config in catalog.projects():
        active = catalog.active(name)
        prefix = f"/boards/{name}/"
        branch = config.get("branch", "")
        branches = sorted(set(config["branches"]) | ({branch} if branch else set()))
        if active:
            controls = f"""<p>Activo · {escape(active['base'])} · {escape(active['executor'])}</p>
                <p><a href="{prefix}">Abrir tablero</a></p>
                <form action="/projects/{name}/close" method="post"><button>Esperar y cerrar</button></form>"""
        else:
            controls = f"""<form action="/projects/{name}/start" method="post">
                <label>Rama <select name="branch" required>{options(branches, branch)}</select></label>
                <label>Agente <select name="executor" required>{options(installed, config.get('executor'))}</select></label>
                <label>Workflow <select name="workflow" required>
                {options(catalog.workflows, config.get('workflow'))}</select></label>
                <label><input type="checkbox" name="push" {"checked" if config.get("push") else ""}>
                Publicar tras integrar</label><button {"disabled" if not installed or not branches else ""}>Levantar tablero</button>
                </form><form action="/projects/{name}/refresh" method="post"><button>Actualizar ramas</button></form>"""
        title = escape(config.get("name", name))
        cards.append((not active, f"<section><h2>{title}</h2><p>{escape(config['remote'])}</p>{controls}</section>"))
    status = "" if installed else "<p>No hay agentes disponibles en el servidor.</p>"
    return page("Tableros", f"""
        <nav><a href="/agents">Agentes</a></nav>{status}{''.join(card for _, card in sorted(cards))}
        <section><h2>Añadir proyecto</h2><form action="/projects" method="post">
        <label>Nombre <input name="name" required pattern="[A-Za-z0-9][A-Za-z0-9\\-]{{0,62}}"></label>
        <label>URL Git <input name="remote" required placeholder="git@github.com:equipo/proyecto.git"></label>
        <button>Añadir</button></form></section>""")


def agents_page(agents):
    task = agents.view()
    busy = task and task[2] == "running"
    cards = []
    refresh = False
    for name in EXECUTORS:
        title = agent_tools.LABELS[name]
        version, state = agents.status(name)
        installed = agents.executable(name)
        controls = ""
        if agents.supported and not busy:
            action, button = ("login", "Conectar") if installed else ("install", "Instalar")
            fields = ""
            if name == "opencode" and installed:
                fields = """<label>Proveedor <input name="provider" placeholder="anthropic" required></label>
                    <label>Método <input name="method" value="key" required></label>
                    <a href="https://opencode.ai/docs/cli/providers/" target="_blank" rel="noopener noreferrer">Métodos de conexión</a>"""
            controls = f'<form action="/agents/{name}/{action}" method="post">{fields}<button>{button}</button></form>'
        if task and task[0] == name:
            _, action, result, link, code, terminal = task
            if result == "running":
                state = "Instalando…" if action == "install" else "Conectando…"
                if link:
                    controls += f'<p><a href="{escape(link)}" target="_blank" rel="noopener noreferrer">Abrir autorización</a></p>'
                if code:
                    controls += f"<p>Código de un solo uso <strong>{escape(code)}</strong></p>"
                if terminal:
                    controls += f"""<form action="/agents/{name}/submit" method="post">
                        <label>Código o clave <input name="value" type="password" maxlength="2048" autocomplete="off"></label>
                        <button>Enviar o continuar</button></form>"""
                controls += f"""<form action="/agents/{name}/cancel" method="post"><button>Cancelar</button>
                    <a href="/agents">Actualizar estado</a></form>"""
                refresh = not (terminal or link)
            else:
                messages = {
                    "done": "Instalación completada." if action == "install" else "Inicio de sesión completado.",
                    "failed": "La operación ha fallado. Comprueba los requisitos de instalación o login y vuelve a intentarlo.",
                    "expired": "Ha caducado el tiempo de la operación.",
                    "cancelled": "Operación cancelada.",
                }
                controls = f"<p>{messages[result]}</p>" + controls
        details = f"{state} · {version}" if version else state
        cards.append(f"<section><h2>{title}</h2><p>{escape(details)}</p>{controls}</section>")
    availability = "" if agents.supported else "<p>La gestión de agentes requiere Linux y una cuenta sin privilegios.</p>"
    return page("Agentes", f'<nav><a href="/">Tableros</a></nav>{availability}{"".join(cards)}', refresh=refresh)


def page(title, content, refresh=False):
    reload = '<meta http-equiv="refresh" content="2;url=/agents">' if refresh else ""
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">{reload}<title>{title}</title>
    <style>
    :root {{ color-scheme: dark; font: 16px system-ui; background: #10141d; color: #eef2ff }}
    main {{ max-width: 62rem; margin: auto; padding: 1.5rem }}
    nav {{ margin-bottom: 1rem }}
    section {{ border: 1px solid #3a4760; border-radius: .6rem; padding: 1rem; margin-bottom: 1rem }}
    h2 {{ margin-top: 0 }} p {{ overflow-wrap: anywhere }}
    form {{ display: flex; flex-wrap: wrap; align-items: end; gap: .75rem; margin: .5rem 0 }}
    label {{ display: grid; gap: .25rem }} label:has(input[type=checkbox]) {{ display: flex }}
    input, select, button {{ font: inherit; padding: .5rem }}
    a {{ color: #a9cbff }} button {{ cursor: pointer }}
    </style><main><h1>{title}</h1>{content}</main></html>"""


def handler(catalog, origins, password, lan=None):
    expected = hashlib.sha256(f"board:{password}".encode()).digest()
    origins_by_host = {urlsplit(origin).netloc.lower(): origin for origin in origins}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def headers_for(self, kind, length=None):
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            if length is not None:
                self.send_header("Content-Length", str(length))

        def reply(self, status, body="", **headers):
            data = body.encode()
            self.send_response(status)
            self.headers_for("text/html; charset=utf-8", len(data))
            for name, value in headers.items():
                self.send_header(name.replace("_", "-"), value)
            self.end_headers()
            self.wfile.write(data)

        def authenticated(self):
            scheme, _, value = self.headers.get("Authorization", "").partition(" ")
            try:
                supplied = hashlib.sha256(base64.b64decode(value, validate=True)).digest()
            except (ValueError, binascii.Error):
                supplied = b""
            if scheme.lower() == "basic" and secrets.compare_digest(expected, supplied):
                return True
            self.reply(401, WWW_Authenticate='Basic realm="Workflow Board", charset="UTF-8"')
            return False

        def do_GET(self):
            self.dispatch()

        def do_POST(self):
            self.dispatch()

        def dispatch(self):
            origin = origins_by_host.get(self.headers.get("Host", "").lower())
            if origin is None:
                return self.reply(421)
            if lan is not None:
                if ip_address(self.client_address[0]) not in lan:
                    return self.reply(403)
            elif not self.authenticated():
                return
            if self.command == "POST" and self.headers.get("Origin") != origin:
                return self.reply(403)
            path = urlsplit(self.path).path
            try:
                match = re.fullmatch(rf"/boards/({PROJECT})(/.*)", path)
                if match:
                    return self.proxy(match[1], match[2])
                if self.command == "GET" and path == "/":
                    return self.reply(200, dashboard(catalog))
                if path == "/agents" and self.command == "GET":
                    return self.reply(200, agents_page(catalog.agents), Content_Security_Policy=(
                        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                        "base-uri 'none'; frame-ancestors 'none'"))
                if self.command == "POST" and path.startswith("/agents/"):
                    return self.agent_action(path)
                if self.command == "POST":
                    return self.project_action(path)
                return self.reply(404)
            except (ValueError, engine.WorkflowError, subprocess.SubprocessError, OSError) as error:
                return self.reply(409, page("No se pudo completar la operación",
                                           f'<pre>{escape(str(error))}</pre><a href="/">Volver a tableros</a>'))

        def body(self):
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get("Transfer-Encoding") or not 0 <= length <= MAX_BODY:
                raise ValueError("Tamaño de solicitud no válido.")
            return self.rfile.read(length)

        def project_action(self, path):
            form = parse_qs(self.body().decode("utf-8"))
            fields = {key: values[0] for key, values in form.items()}
            if path == "/projects":
                catalog.add(fields.get("name", ""), fields.get("remote", ""))
            else:
                match = re.fullmatch(rf"/projects/({PROJECT})/(start|refresh|close)", path)
                if not match:
                    return self.reply(404)
                name, action = match.groups()
                if action == "start":
                    catalog.start(name, fields.get("branch", ""), fields.get("executor", ""),
                                  fields.get("workflow", ""), fields.get("push") == "on")
                elif action == "refresh":
                    catalog.refresh(name)
                else:
                    return self.proxy(name, "/api/close", close=True)
            return self.reply(303, Location="/")

        def agent_action(self, path):
            match = re.fullmatch(r"/agents/(codex|claude|opencode)/(install|login|submit|cancel)", path)
            if not match:
                return self.reply(404)
            name, action = match.groups()
            fields = parse_qs(self.body().decode("utf-8"), keep_blank_values=True)
            agents = catalog.agents
            if action == "submit":
                agents.submit(name, fields.get("value", [""])[0])
            elif action == "cancel":
                agents.cancel(name)
            else:
                agents.start(name, action, fields.get("provider", [""])[0], fields.get("method", [""])[0])
            return self.reply(303, Location="/agents")

        def proxy(self, name, path, close=False):
            if path != "/" and not path.startswith("/api/"):
                return self.reply(404)
            info = catalog.active(name)
            if not info:
                return self.reply(404, page("Tablero cerrado", '<a href="/">Volver a tableros</a>'))
            body = b'{"mode":"idle"}' if close else self.body() if self.command == "POST" else None
            headers = {"X-Board-Token": info["token"], "Content-Type": "application/json"}
            with closing(http.client.HTTPConnection("127.0.0.1", info["port"], timeout=45)) as backend:
                backend.request(self.command, path, body=body, headers=headers)
                try:
                    response = backend.getresponse()
                except http.client.RemoteDisconnected:
                    if close and not catalog.active(name):
                        return self.reply(303, Location="/")
                    return self.reply(502)
                if close and response.status == 200:
                    return self.reply(303, Location="/")
                kind = response.getheader("Content-Type", "application/octet-stream")
                self.send_response(response.status)
                self.headers_for(kind, response.getheader("Content-Length"))
                if kind.startswith("text/html") and path != "/":
                    self.send_header("Content-Security-Policy", "sandbox allow-scripts")
                if path == "/api/events":
                    self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                try:
                    while chunk := response.read1(65536):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except (OSError, http.client.HTTPException):
                    self.close_connection = True

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--workflow", required=True, action="append", type=Path)
    parser.add_argument("--origin", required=True, action="append", help="Allowed HTTPS origin without a trailing slash; repeat for aliases")
    parser.add_argument("--allow-unauthenticated-from", type=ip_network, metavar="CIDR",
                        help="Allow access only from this network without a password (requires direct HTTPS)")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
    parser.add_argument("--jobs", type=int, default=2, help="Concurrent stages per board")
    args = parser.parse_args()
    origins = []
    for value in args.origin:
        origin = urlsplit(value)
        if (not origin.hostname or origin.scheme != "https" or origin.username is not None
                or origin.path or origin.query or origin.fragment):
            parser.error("--origin must be an HTTPS origin without a path")
        origins.append(f"https://{origin.netloc.lower()}")
    if bool(args.cert) != bool(args.key) or (not args.cert and args.bind != "127.0.0.1"):
        parser.error("Provide --cert and --key together. Without TLS, only loopback is supported behind an HTTPS proxy.")
    password = os.environ.pop("WORKFLOW_BOARD_PASSWORD", "")
    if args.allow_unauthenticated_from is not None and not args.cert:
        parser.error("--allow-unauthenticated-from requires direct HTTPS with --cert and --key")
    if args.allow_unauthenticated_from is None and len(password) < 16:
        parser.error("Set WORKFLOW_BOARD_PASSWORD to a strong password of at least 16 characters")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    workflows = {}
    for folder in args.workflow:
        if folder.name in workflows:
            parser.error("Workflow folder names must be distinct")
        engine.Flow(folder.resolve())
        workflows[folder.name] = folder.resolve()
    catalog = Catalog(args.data, workflows, args.jobs)
    with ThreadingHTTPServer((args.bind, args.port),
                             handler(catalog, origins, password, args.allow_unauthenticated_from)) as server:
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(args.cert, args.key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        print(f"Workflow Board: {', '.join(origins)}", flush=True)
        try:
            server.serve_forever()
        finally:
            catalog.agents.shutdown()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (engine.WorkflowError, OSError, ValueError) as error:
        sys.exit(str(error))
