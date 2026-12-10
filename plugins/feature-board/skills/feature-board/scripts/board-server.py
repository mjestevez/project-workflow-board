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
import shutil
import stat
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from email import policy
from email.parser import BytesParser
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


engine = importlib.import_module("feature-board")
agent_tools = importlib.import_module("board-agents")
EXECUTORS = tuple(agent_tools.PACKAGES)
PROJECT = r"[a-z0-9][a-z0-9-]{0,62}"
MAX_BODY = 128 * 1024
# Wrong passwords one address may send before it waits, and how long it waits: the portal may face the internet.
FAILURES_ALLOWED = 5
LOCKOUT = 15 * 60
PORTAL_STYLE = engine.PAGE.with_name("portal.css").read_text(encoding="utf-8")
ICONS = {
    "grid": "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
    "agents": "M7 8h10a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3Zm5 0V4m-2 0h4M8 13h.01M16 13h.01M9 17h6",
    "git": "M6 9v6m12-6v2a4 4 0 0 1-4 4H6m2-8a2 2 0 1 1-4 0 2 2 0 0 1 4 0Zm12 0a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM8 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z",
    "plus": "M12 5v14M5 12h14",
    "play": "m8 5 12 7-12 7V5Z",
    "open": "M13 5h6v6m0-6-8 8m5 0v5H5V7h5",
    "power": "M12 3v9m5-6a8 8 0 1 1-10 0",
    "refresh": "M19 11a7 7 0 0 0-12-5L4 9m0 0V4m0 5h5m-4 4a7 7 0 0 0 12 5l3-3m0 0v5m0-5h-5",
    "download": "M12 4v11m-4-4 4 4 4-4M5 16v4h14v-4",
    "link": "m10 13 4-4m-6 7-1 1a3 3 0 0 1-4-4l4-4a3 3 0 0 1 4 0m5-2 1-1a3 3 0 0 1 4 4l-4 4a3 3 0 0 1-4 0",
    "send": "m4 5 16 7-16 7 3-7-3-7Zm3 7h13",
    "close": "m6 6 12 12M18 6 6 18",
    "back": "M19 12H5m0 0 6 6m-6-6 6-6",
}


def icon(name):
    return (f'<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
            f'<path d="{ICONS[name]}"/></svg>')


def button(label, symbol, tone="secondary", disabled=False):
    return (f'<button type="submit" class="action {tone}"{" disabled" if disabled else ""}>'
            f'{icon(symbol)}{escape(label)}</button>')


def action_link(href, label, symbol, tone="secondary", external=False):
    target = ' target="_blank" rel="noopener noreferrer"' if external else ""
    return f'<a class="action {tone}" href="{escape(href)}"{target}>{icon(symbol)}{escape(label)}</a>'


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


def options(values, selected="", labels=None):
    return "".join(
        f'<option value="{escape(value)}"{" selected" if value == selected else ""}>{escape((labels or {}).get(value, value))}</option>'
        for value in values
    )


class Catalog:
    def __init__(self, root, workflows):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.workflows = workflows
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
            args = ["--base", branch, "--executor", executor, "--workflow", str(self.workflows[workflow])]
            if push:
                args.append("--push")
            engine.command(sys.executable, "-B", str(engine.SCRIPT), *args, "open", cwd=checkout,
                           timeout=30, env=self.agents.environment())
            config.update(branch=branch, executor=executor, workflow=workflow, push=push)
            engine.write_json(self.project(name) / "project.json", config)


    def delete(self, name, confirm):
        """Delete a project with every branch checkout, its boards' state and their work in progress."""
        with self.lock:
            config = self.config(name)
            if self.active(name):
                raise ValueError("Cierra el tablero del proyecto antes de borrarlo.")
            if confirm.strip() != config.get("name", name):
                raise ValueError("Escribe el nombre del proyecto para confirmar el borrado.")
            folder = self.project(name)
            scratch = []
            for checkout in self.checkouts(name):
                try:
                    scratch.append(engine.activity_dir(checkout))
                except (engine.WorkflowError, OSError, subprocess.SubprocessError):
                    pass
            # Out of the catalog first, so a half-deleted folder never shows as a project.
            doomed = Path(tempfile.mkdtemp(prefix=".deleting-", dir=self.root)) / name
            folder.rename(doomed)

            def writable(function, path, _):
                os.chmod(path, stat.S_IWRITE)
                function(path)
            # Git keeps its objects read-only.
            hook = {"onexc": writable} if sys.version_info >= (3, 12) else {"onerror": writable}
            shutil.rmtree(doomed.parent, **hook)
            for path in scratch:
                shutil.rmtree(path, ignore_errors=True)


def dashboard(catalog):
    installed = [executor for executor in EXECUTORS if catalog.agents.available(executor)]
    cards = []
    for name, config in catalog.projects():
        active = catalog.active(name)
        prefix = f"/boards/{name}/"
        branch = config.get("branch", "")
        branches = sorted(set(config["branches"]) | ({branch} if branch else set()))
        if active:
            controls = f"""<p class="metadata">{escape(active['base'])} · {escape(active['executor'])}</p>
                <div class="actions">{action_link(prefix, "Abrir tablero", "open", "launch")}
                <form action="/projects/{name}/close" method="post">
                {button("Esperar y cerrar", "power", "warning")}</form></div>"""
        else:
            controls = f"""<form class="form-stack" action="/projects/{name}/start" method="post">
                <div class="field-grid">
                    <label>Rama <select name="branch" required>{options(branches, branch)}</select></label>
                    <label>Agente <select name="executor" required>{options(installed, config.get('executor'))}</select></label>
                    <label>Workflow <select name="workflow" required>
                    {options(catalog.workflows, config.get('workflow'), {name: f"{name} · {version}" if (version := engine.plugin_version(folder)) else name
                                                         for name, folder in catalog.workflows.items()})}</select></label>
                </div>
                <div class="actions">
                    {button("Levantar tablero", "play", "launch", disabled=not installed or not branches)}
                    <label class="check"><input type="checkbox" name="push" {"checked" if config.get("push") else ""}>
                    Publicar tras integrar</label>
                </div>
                </form><form action="/projects/{name}/refresh" method="post">{button("Actualizar ramas", "refresh")}</form>
                <details class="delete-project"><summary>Borrar proyecto</summary>
                <form class="form-stack" action="/projects/{name}/delete" method="post">
                    <p class="metadata">Se borran todas sus ramas descargadas y el trabajo sin publicar. No se puede deshacer.</p>
                    <label>Escribe <b>{escape(config.get("name", name))}</b> para confirmar
                    <input name="confirm" required autocomplete="off"></label>
                    {button("Borrar proyecto", "close", "danger")}
                </form></details>"""
        title = escape(config.get("name", name))
        status = '<span class="badge ready">Activo</span>' if active else '<span class="badge">Sin arrancar</span>'
        cards.append((not active, f"""<section class="panel project-card{' active' if active else ''}">
            <header class="panel-head"><span class="panel-mark">{icon("git")}</span>
                <div class="panel-title"><h2>{title}</h2><p class="remote">{escape(config['remote'])}</p></div>
                {status}
            </header>{controls}</section>"""))
    notice = "" if installed else '<p class="feedback">No hay agentes disponibles en el servidor.</p>'
    projects = "".join(card for _, card in sorted(cards))
    empty = f'<p class="panel empty">{icon("git")} Aún no hay proyectos.</p>' if not cards else ""
    active_count = sum(not stopped for stopped, _ in cards)
    summary = f"{len(cards)} {'proyecto' if len(cards) == 1 else 'proyectos'} · {active_count} {'activo' if active_count == 1 else 'activos'}"
    return page("Tableros", f"""
        {notice}<div class="workspace">
            <div class="project-list">{projects}{empty}</div>
            <section class="panel add-project">
                <header class="panel-head"><span class="panel-mark">{icon("plus")}</span><h2>Añadir proyecto</h2></header>
                <form class="form-stack" action="/projects" method="post">
                    <label>Nombre <input name="name" required pattern="[A-Za-z0-9][A-Za-z0-9\\-]{{0,62}}"></label>
                    <label>URL Git <input name="remote" required placeholder="git@github.com:equipo/proyecto.git"></label>
                    {button("Añadir proyecto", "plus", "primary")}
                </form>
            </section>
        </div>""", current="/", summary=summary)


def agents_page(agents):
    task = agents.view()
    busy = task and task[2] == "running"
    cards = []
    refresh = False
    for name in EXECUTORS:
        title = agent_tools.LABELS[name]
        version, state = agents.status(name)
        installed = agents.executable(name)
        config_loaded = name == "opencode" and installed and agents.opencode_config.is_file()
        if config_loaded:
            state = "Configuración cargada"
        controls = ""
        if agents.supported and not busy:
            action, label, symbol, tone = ("login", "Conectar", "link", "connect") if installed else (
                "install", "Instalar", "download", "primary")
            fields = ""
            if name == "opencode" and installed:
                fields = """<div class="field-grid">
                        <label>Proveedor <input name="provider" placeholder="anthropic" required></label>
                        <label>Método <input name="method" value="key" required></label>
                    </div>
                    <a class="help-link" href="https://opencode.ai/docs/cli/providers/" target="_blank" rel="noopener noreferrer">Métodos de conexión</a>"""
            controls = f'''<form class="form-stack" action="/agents/{name}/{action}" method="post">
                {fields}<div class="actions">{button(label, symbol, tone)}</div></form>'''
            if name == "opencode" and installed:
                label = "Reemplazar configuración" if config_loaded else "Cargar configuración"
                controls += f'''<form class="form-stack" action="/agents/opencode/config" method="post"
                    enctype="multipart/form-data">
                    <label>opencode.json <input name="config" type="file" accept=".json,application/json" required></label>
                    <div class="actions">{button(label, "send")}</div></form>'''
        if task and task[0] == name:
            _, action, result, link, code, terminal = task
            if result == "running":
                state = "Instalando…" if action == "install" else "Conectando…"
                if link:
                    controls += f'<div class="actions">{action_link(link, "Abrir autorización", "open", "connect", external=True)}</div>'
                if code:
                    controls += f'<p class="device-code">Código de un solo uso <strong>{escape(code)}</strong></p>'
                if terminal:
                    controls += f"""<form class="form-stack" action="/agents/{name}/submit" method="post">
                        <label>Código o clave <input name="value" type="password" maxlength="2048" autocomplete="off"></label>
                        <div class="actions">{button("Enviar o continuar", "send", "primary")}</div></form>"""
                controls += f"""<div class="actions"><form action="/agents/{name}/cancel" method="post">
                    {button("Cancelar", "close", "danger")}</form>
                    {action_link("/agents", "Actualizar estado", "refresh")}</div>"""
                refresh = not (terminal or link)
            else:
                messages = {
                    "done": "Instalación completada." if action == "install" else "Inicio de sesión completado.",
                    "failed": "La operación ha fallado. Comprueba los requisitos de instalación o login y vuelve a intentarlo.",
                    "expired": "Ha caducado el tiempo de la operación.",
                    "cancelled": "Operación cancelada.",
                }
                controls = f'<p class="feedback {result}" role="status">{messages[result]}</p>' + controls
        badge = "ready" if state in {"Listo", "Configuración cargada"} else "waiting" if installed else ""
        version_label = f'<span class="version">{escape(version)}</span>' if version else ""
        cards.append(f"""<section class="panel agent-card {name}">
            <header class="panel-head"><span class="panel-mark">{icon("agents")}</span>
                <div class="panel-title"><h2>{title}</h2><div class="agent-state">
                    <span class="badge {badge}">{escape(state)}</span>{version_label}
                </div></div>
            </header>{controls}</section>""")
    availability = "" if agents.supported else '<p class="feedback">La gestión de agentes requiere Linux y una cuenta sin privilegios.</p>'
    return page("Agentes", f'{availability}<div class="agent-grid">{"".join(cards)}</div>', current="/agents", refresh=refresh)


def page(title, content, current=None, summary="", refresh=False):
    reload = '<meta http-equiv="refresh" content="2;url=/agents">' if refresh else ""
    links = "".join(
        f'<a class="nav-item" href="{href}"{" aria-current=page" if href == current else ""}>{icon(symbol)}{label}</a>'
        for href, label, symbol in (("/", "Tableros", "grid"), ("/agents", "Agentes", "agents"))
    )
    subtitle = f'<p class="summary">{escape(summary)}</p>' if summary else ""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">{reload}<title>{escape(title)} · Workflow Board</title>
    <style>{PORTAL_STYLE}</style></head>
    <body><header class="topbar"><div class="shell">
        <a class="brand" href="/"><span class="brand-mark">{icon("grid")}</span><span>Workflow <strong>Board</strong></span></a>
        <nav class="navigation" aria-label="Navegación principal">{links}</nav>
    </div></header>
    <main class="shell"><div class="page-title"><h1>{escape(title)}</h1>{subtitle}</div>{content}</main>
    <footer class="version">Workflow Board {escape(engine.BOARD_VERSION)}</footer></body></html>"""


def message_page(title, message=""):
    details = f"<pre>{escape(message)}</pre>" if message else ""
    return page(title, f'<section class="panel error-panel">{details}'
                f'{action_link("/", "Volver a tableros", "back", "primary")}</section>')


class Throttle:
    """Wrong passwords by client address: after `allowed` of them in `lockout` seconds, that address waits."""

    def __init__(self, allowed=FAILURES_ALLOWED, lockout=LOCKOUT, clock=time.monotonic):
        self.allowed, self.lockout, self.clock = allowed, lockout, clock
        self.failures, self.lock = {}, threading.Lock()

    def wait(self, address):
        """Seconds the address still has to wait, or 0."""
        with self.lock:
            count, since = self.failures.get(address, (0, 0))
            left = since + self.lockout - self.clock()
            if left <= 0:
                self.failures.pop(address, None)
                return 0
            return int(left) + 1 if count >= self.allowed else 0

    def fail(self, address):
        with self.lock:
            now = self.clock()
            if len(self.failures) > 10_000:
                self.failures = {key: value for key, value in self.failures.items() if value[1] + self.lockout > now}
            count, since = self.failures.get(address, (0, now))
            self.failures[address] = (count + 1, since) if since + self.lockout > now else (1, now)

    def succeed(self, address):
        with self.lock:
            self.failures.pop(address, None)


def handler(catalog, origins, password, lan=None, proxies=(), throttle=None):
    throttle = throttle or Throttle()
    proxies = {ip_address(item) for item in proxies}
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

        def client(self):
            """The client's address: behind a trusted proxy, the last one it appended to X-Forwarded-For."""
            address = ip_address(self.client_address[0])
            if address in proxies:
                try:
                    return ip_address(self.headers.get("X-Forwarded-For", "").split(",")[-1].strip())
                except ValueError:
                    pass
            return address

        def authenticated(self):
            address = self.client()
            if wait := throttle.wait(address):
                self.reply(429, message_page("Demasiados intentos", "Espera unos minutos antes de volver a probar la clave."),
                           Retry_After=str(wait))
                return False
            header = self.headers.get("Authorization", "")
            scheme, _, value = header.partition(" ")
            try:
                supplied = hashlib.sha256(base64.b64decode(value, validate=True)).digest()
            except (ValueError, binascii.Error):
                supplied = b""
            if scheme.lower() == "basic" and secrets.compare_digest(expected, supplied):
                throttle.succeed(address)
                return True
            if header:
                throttle.fail(address)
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
                return self.reply(409, message_page("No se pudo completar la operación", str(error)))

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
                match = re.fullmatch(rf"/projects/({PROJECT})/(start|refresh|close|delete)", path)
                if not match:
                    return self.reply(404)
                name, action = match.groups()
                if action == "start":
                    catalog.start(name, fields.get("branch", ""), fields.get("executor", ""),
                                  fields.get("workflow", ""), fields.get("push") == "on")
                elif action == "refresh":
                    catalog.refresh(name)
                elif action == "delete":
                    catalog.delete(name, fields.get("confirm", ""))
                else:
                    return self.proxy(name, "/api/close", close=True)
            return self.reply(303, Location="/")

        def agent_action(self, path):
            if path == "/agents/opencode/config":
                if self.headers.get_content_type() != "multipart/form-data":
                    raise ValueError("Selecciona un archivo opencode.json.")
                content_type = self.headers["Content-Type"].encode("ascii")
                message = BytesParser(policy=policy.default).parsebytes(
                    b"Content-Type: " + content_type + b"\r\n\r\n" + self.body())
                parts = list(message.iter_parts())
                if (message.defects or len(parts) != 1
                        or parts[0].get_param("name", header="content-disposition") != "config"
                        or not parts[0].get_filename() or parts[0].is_multipart()):
                    raise ValueError("Selecciona un archivo opencode.json.")
                catalog.agents.save_opencode_config(parts[0].get_payload(decode=True))
                return self.reply(303, Location="/agents")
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
                return self.reply(404, message_page("Tablero cerrado"))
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
    parser.add_argument("--trusted-proxy", action="append", type=ip_address, default=[], metavar="IP",
                        help="A reverse proxy whose X-Forwarded-For names the client, for the password throttle; repeat")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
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
    workflows = {}
    for folder in args.workflow:
        if folder.name in workflows:
            parser.error("Workflow folder names must be distinct")
        engine.Manifest(folder.resolve())
        workflows[folder.name] = folder.resolve()
    catalog = Catalog(args.data, workflows)
    with ThreadingHTTPServer((args.bind, args.port),
                             handler(catalog, origins, password, args.allow_unauthenticated_from,
                                     args.trusted_proxy)) as server:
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
