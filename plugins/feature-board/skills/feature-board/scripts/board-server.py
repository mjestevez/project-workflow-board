"""Host private workflow boards behind a single HTTPS entry point."""

import argparse
import hashlib
import http.client
import importlib
import json
from ipaddress import ip_address, ip_network
import os
import re
import secrets
import shutil
import stat
import sqlite3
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
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


engine = importlib.import_module("feature-board")
push = importlib.import_module("board-push")
agent_tools = importlib.import_module("board-agents")
EXECUTORS = tuple(agent_tools.PACKAGES)
PROJECT = r"[a-z0-9][a-z0-9-]{0,62}"
MAX_BODY = 128 * 1024
# Wrong passwords one address may send before it waits, and how long it waits: the portal may face the internet.
FAILURES_ALLOWED = 5
LOCKOUT = 15 * 60
SESSION_LENGTH = 30 * 24 * 60 * 60
SESSION_COOKIE = "__Host-workflow-board"
PORTAL_CSP = ("default-src 'none'; img-src 'self' data:; manifest-src 'self'; style-src 'unsafe-inline'; "
              "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
PUBLIC_ASSETS = {
    "/apple-touch-icon.png": "image/png",
    "/workflow-192.png": "image/png",
    "/workflow-512.png": "image/png",
    "/notifications-sw.js": "application/javascript",
    "/notifications.js": "application/javascript",
    "/manifest.webmanifest": "application/manifest+json",
}
PORTAL_STYLE = engine.ui_style() + engine.PAGE.with_name("portal.css").read_text(encoding="utf-8")


def icon(name):
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><use href="#icon-{name}"/></svg>'


def button(label, symbol, tone="secondary", disabled=False, testid=""):
    identifier = f' data-testid="{testid}"' if testid else ""
    return (f'<button type="submit" class="action {tone}"{" disabled" if disabled else ""}'
            f'{identifier}>'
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

    def add(self, name, remote, origin="remote"):
        if not re.fullmatch(PROJECT, name, re.IGNORECASE | re.ASCII):
            raise ValueError("El nombre admite letras, números y guiones.")
        folder = self.project(name.lower())
        if origin not in ("remote", "local"):
            raise ValueError("Elige un tipo de proyecto válido.")
        if origin == "remote":
            remote = repository_url(remote)
        with self.lock:
            if folder.exists():
                raise ValueError("Ya existe un proyecto con ese nombre.")
            if origin == "remote" and any(config.get("remote") == remote for _, config in self.projects()):
                raise ValueError("Ya existe un proyecto con esa URL.")
            branches = self.branches(remote) if origin == "remote" else []
            with tempfile.TemporaryDirectory(dir=self.root) as temporary:
                staged = Path(temporary) / "project"
                staged.mkdir()
                config = {"name": name, "branches": branches}
                if origin == "local":
                    initial = staged / "initial"
                    initial.mkdir()
                    self.git("init", cwd=initial)
                    (initial / "README.md").write_text(f"# {name}\n", encoding="utf-8")
                    self.git("add", "--", "README.md", cwd=initial)
                    self.git("-c", "user.name=Workflow Board", "-c", "user.email=workflow-board@localhost",
                             "commit", "-m", "Initial commit", cwd=initial)
                    branch = self.git("symbolic-ref", "--short", "HEAD", cwd=initial).strip()
                    workspace = staged / f"branch-{hashlib.sha256(branch.encode()).hexdigest()}"
                    workspace.mkdir()
                    initial.rename(workspace / "checkout")
                    config.update(origin="local", branches=[branch], branch=branch)
                else:
                    config["remote"] = remote
                engine.write_json(staged / "project.json", config)
                # mkdir reserves the name without ever replacing an existing directory.
                try:
                    folder.mkdir()
                except FileExistsError:
                    raise ValueError("Ya existe un proyecto con ese nombre.") from None
                try:
                    for child in staged.iterdir():
                        if child.name != "project.json":
                            child.rename(folder / child.name)
                    (staged / "project.json").rename(folder / "project.json")
                except BaseException:
                    shutil.rmtree(folder)
                    raise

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
            if config.get("origin") == "local":
                raise ValueError("Un proyecto local no tiene ramas remotas que actualizar.")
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
            local = config.get("origin") == "local"
            if local and push:
                raise ValueError("Un proyecto local no se puede publicar sin remoto.")
            if self.active(name):
                raise ValueError("Cierra el tablero activo antes de abrir otro para este proyecto.")
            if executor not in EXECUTORS or not self.agents.available(executor):
                raise ValueError("El ejecutor no está disponible. Comprueba su estado en Agentes.")
            if workflow not in self.workflows:
                raise ValueError("Elige un workflow instalado.")
            key = hashlib.sha256(branch.encode()).hexdigest()
            workspace = self.project(name) / f"branch-{key}"
            checkout = workspace / "checkout"
            if local and (branch not in config["branches"] or not checkout.is_dir()):
                raise ValueError("Elige una rama local del catálogo disponible.")
            if not checkout.is_dir():
                if branch not in config["branches"]:
                    raise ValueError("Elige una rama del catálogo.")
                with tempfile.TemporaryDirectory(dir=self.project(name)) as temporary:
                    staged = Path(temporary) / "workspace"
                    staged.mkdir()
                    self.git("clone", "--branch", branch, "--", config["remote"], str(staged / "checkout"))
                    staged.rename(workspace)
            elif not local:
                self.git("fetch", "origin", f"refs/heads/{branch}", cwd=checkout)
                self.git("merge", "--ff-only", "FETCH_HEAD", cwd=checkout)
            args = ["--base", branch, "--executor", executor, "--workflow", str(self.workflows[workflow]),
                    "--portal-project"]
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


def dashboard(catalog, signed_in=False, local_form=False, error="", name_value=""):
    installed = [executor for executor in EXECUTORS if catalog.agents.available(executor)]
    cards = []
    for name, config in catalog.projects():
        active = catalog.active(name)
        prefix = f"/boards/{name}/"
        branch = config.get("branch", "")
        branches = sorted(set(config["branches"]) | ({branch} if branch else set()))
        title = escape(config.get("name", name))
        local = config.get("origin") == "local"
        publish = '' if local else ('<label class="check"><input type="checkbox" name="push" '
                                    + ('checked' if config.get("push") else '') + '> Publicar tras integrar</label>')
        refresh = '' if local else (f'<form id="refresh-{name}" action="/projects/{name}/refresh" method="post">'
                                   f'<button class="action secondary icon-only" title="Actualizar ramas" '
                                   f'aria-label="Actualizar ramas de {title}">{icon("refresh")}</button></form>')
        tools = ""
        if active:
            controls = f"""<p class="metadata">{escape(active['base'])} · {escape(active['executor'])}</p>
                <div class="actions">{action_link(prefix, "Abrir tablero", "open", "launch")}
                <form action="/projects/{name}/close" method="post">
                {button("Esperar y cerrar", "power", "warning")}</form></div>"""
        else:
            blockers = ""
            if not branches and not local:
                blockers += f'<div>Faltan ramas. <button class="action secondary" type="submit" form="refresh-{name}">Actualizar ramas</button></div>'
            if not installed:
                blockers += '<div>Falta un agente disponible. <a class="help-link" href="/agents">Ir a Agentes</a></div>'
            controls = f"""<form class="form-stack" action="/projects/{name}/start" method="post">
                <div class="field-grid">
                    <label>Rama <select name="branch" required {"data-testid=portal.proyecto-local.rama" if local else ""}>{options(branches, branch) or '<option value="">Sin ramas</option>'}</select></label>
                    <label>Agente <select name="executor" required {"data-testid=portal.proyecto-local.agente" if local else ""}>{options(installed, config.get('executor')) or '<option value="">Sin agentes</option>'}</select></label>
                    <label>Workflow <select name="workflow" required {"data-testid=portal.proyecto-local.workflow" if local else ""}>
                    {options(catalog.workflows, config.get('workflow'), {name: f"{name} · {version}" if (version := engine.plugin_version(folder)) else name
                                                         for name, folder in catalog.workflows.items()})}</select></label>
                </div>
                <div class="actions">
                    {button("Levantar tablero", "play", "launch", disabled=not installed or not branches, testid="portal.proyecto-local.levantar" if local else "")}
                    {publish}
                </div>
                {f'<div class="blockers">{blockers}</div>' if blockers else ''}
                </form>"""
            tools = f"""<div class="actions project-tools">
                {refresh}
                <button type="button" class="action danger icon-only" aria-haspopup="dialog"
                    title="Borrar proyecto" aria-label="Borrar proyecto {title}"
                    onclick="this.focus(); this.nextElementSibling.showModal(); fitConfirmation()">{icon("trash")}</button>
                <dialog class="dialog delete-project" data-testid="portal.borrado.dialogo" aria-labelledby="delete-{name}" onclose="this.querySelector('form').reset()">
                    <h2 id="delete-{name}">¿Borrar {title}?</h2>
                    <p>Se borrarán todas sus ramas descargadas y el trabajo sin publicar. No se puede deshacer.</p>
                    <form class="form-stack" action="/projects/{name}/delete" method="post">
                        <label><span>Escribe <b>{title}</b> para confirmar</span>
                            <input name="confirm" required autocomplete="off"></label>
                        <div class="actions">
                            <button class="action" type="button" autofocus onclick="this.closest('dialog').close()">Cancelar</button>
                            {button("Borrar proyecto", "trash", "danger")}
                        </div>
                    </form>
                </dialog>
            </div>"""
        status = '<span class="badge ready">Activo</span>' if active else '<span class="badge stopped">Sin arrancar</span>'
        kind = "activo" if active else "proyecto-local" if local else "remoto"
        cards.append((not active, f"""<section class="card project-card{' active' if active else ''}" data-testid="portal.{kind}.ficha">
            <header class="panel-head"><span class="panel-mark">{icon("git")}</span>
                <div class="panel-title"><h2>{title}</h2><p class="remote" {"data-testid=portal.proyecto-local.origen" if local else ""}>{escape('Proyecto local' if local else config['remote'])}</p></div>
                {status}{tools}
            </header>{controls}</section>"""))
    notice = "" if installed else '<p class="feedback" data-testid="portal.catalogo.aviso">No hay agentes disponibles en el servidor. <a class="help-link" href="/agents">Ir a Agentes</a></p>'
    projects = "".join(card for _, card in sorted(cards))
    empty = f'<p class="card empty" data-testid="portal.catalogo.vacio">{icon("git")} Aún no hay proyectos.</p>' if not cards else ""
    active_count = sum(not stopped for stopped, _ in cards)
    summary = f"{len(cards)} {'proyecto' if len(cards) == 1 else 'proyectos'} · {active_count} {'activo' if active_count == 1 else 'activos'}"
    name_help = '<p class="metadata" id="name-help">De 1 a 63 letras sin tildes (A–Z), números o guiones. Empieza por letra o número.</p>'
    form = (f'''<form class="form-stack" action="/projects" method="post">
                    <input type="hidden" name="origin" value="local">
                    {f'<p class="feedback" role="alert" id="local-error" data-testid="portal.alta.error-local">{escape(error)}</p>' if error else ''}
                    <label>Nombre <input name="name" data-testid="portal.alta.nombre-local" value="{escape(name_value, quote=True)}"
                        {'autofocus aria-invalid="true"' if error else ''} required pattern="[A-Za-z0-9][A-Za-z0-9\\-]{{0,62}}" placeholder="mi-proyecto" aria-describedby="name-help{' local-error' if error else ''}"></label>
                    {name_help}
                    <p class="metadata" data-testid="portal.alta.ayuda-local">Se creará un repositorio local sin remoto.</p>
                    {button("Crear proyecto local", "plus", "primary", testid="portal.alta.crear-local")}
                </form>''' if local_form else '''<form class="form-stack" action="/projects" method="post">
                    <label>Nombre <input name="name" aria-describedby="name-help" data-testid="portal.alta.nombre-remoto" required pattern="[A-Za-z0-9][A-Za-z0-9\\-]{0,62}"></label>
                    ''' + name_help + '''<label>URL Git <input name="remote" data-testid="portal.alta.url" required placeholder="git@github.com:equipo/proyecto.git"></label>
                    ''' + button("Añadir proyecto", "plus", "primary", testid="portal.alta.crear-remoto") + '</form>')
    return page("Tableros", f"""
        {notice}<div class="workspace">
            <div class="project-list">{projects}{empty}</div>
            <section class="card add-project" id="alta" tabindex="-1">
                <header class="panel-head"><span class="panel-mark">{icon("plus")}</span><h2>Añadir proyecto</h2></header>
                <nav class="project-types" aria-label="Tipo de proyecto" data-testid="portal.alta.tipo">
                    <a href="/#alta" {'aria-current="page"' if not local_form else ''}>Repositorio remoto</a>
                    <a href="/?tipo=local#alta" {'aria-current="page"' if local_form else ''}>Proyecto local</a>
                </nav>
                {form}
            </section>
        </div>
        <script>
        const projectName = document.querySelector("#alta [name=name]");
        projectName.addEventListener("input", () => {{
            const value = projectName.value;
            projectName.setCustomValidity(value.length > 63 ? "Usa como máximo 63 caracteres."
                : value.startsWith("-") ? "Empieza por una letra o un número."
                : /[^a-zA-Z0-9-]/.test(value) ? "Usa letras de A a Z, números o guiones, sin espacios ni tildes." : "");
        }});
        // Restore only the blocked project's choices after refreshing branches or visiting Agents.
        for (const form of document.querySelectorAll('form[action$="/start"]')) {{
            const key = "launch:" + form.action;
            const remember = () => {{
                try {{ sessionStorage.setItem(key, new URLSearchParams(new FormData(form)).toString()); }} catch {{}}
            }};
            form.closest(".project-card").querySelector('form[action$="/refresh"]')?.addEventListener("submit", remember);
            form.querySelector(".blockers a")?.addEventListener("click", remember);
            try {{
                const saved = new URLSearchParams(sessionStorage.getItem(key) || "");
                sessionStorage.removeItem(key);
                for (const select of form.querySelectorAll("select")) {{
                    const value = saved.get(select.name);
                    if (value && [...select.options].some(option => option.value === value)) select.value = value;
                }}
                if (saved.size && form.elements.push) form.elements.push.checked = saved.has("push");
            }} catch {{}}
        }}
        // The on-screen keyboard can shrink the visual viewport without resizing the layout.
        const viewport = window.visualViewport;
        function fitConfirmation() {{
            const dialog = document.querySelector(".delete-project[open]");
            if (!dialog || !viewport || viewport.scale !== 1) return;
            dialog.style.setProperty("--visible-height", viewport.height + "px");
            dialog.style.setProperty("--visible-top", viewport.offsetTop + "px");
            if (dialog.querySelector("input:focus")) {{
                document.activeElement.scrollIntoView({{block: "nearest"}});
            }}
        }}
        viewport?.addEventListener("resize", fitConfirmation);
        viewport?.addEventListener("scroll", fitConfirmation);
        </script>""", current="/", summary=summary, signed_in=signed_in)


def agents_page(agents, signed_in=False):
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
        if agents.supported and not (busy and task[0] == name):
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
            if busy:
                controls = f'<fieldset disabled aria-describedby="agent-busy">{controls}</fieldset>'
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
                    "failed": ("La instalación ha fallado. Revisa los permisos del servidor y pulsa Instalar de nuevo."
                               if action == "install" else "La conexión ha fallado. Pulsa Conectar de nuevo y completa la autorización."),
                    "expired": "Ha caducado el tiempo de la operación.",
                    "cancelled": "Operación cancelada.",
                }
                controls = f'<p class="feedback {result}" role="status" data-testid="portal.agentes.resultado">{messages[result]}</p>' + controls
        badge = "ready" if state in {"Listo", "Configuración cargada"} else "waiting" if installed else ""
        version_label = f'<span class="version">{escape(version)}</span>' if version else ""
        cards.append(f"""<section class="card agent-card {name}" id="agent-{name}" tabindex="-1" data-testid="portal.agentes.{name}">
            <header class="panel-head"><span class="panel-mark">{icon("agents")}</span>
                <div class="panel-title"><h2>{title}</h2><div class="agent-state">
                    <span class="badge {badge}">{escape(state)}</span>{version_label}
                </div></div>
            </header>{controls}</section>""")
    availability = "" if agents.supported else '<p class="feedback">La gestión de agentes requiere Linux y una cuenta sin privilegios.</p>'
    if busy:
        active = task[0]
        availability += (f'<p class="feedback" id="agent-busy">Las demás acciones estarán disponibles cuando termine la operación de '
                         f'{escape(agent_tools.LABELS[active])}. <a class="help-link" href="#agent-{active}">Ver operación en curso</a></p>')
    return page("Agentes", f'{availability}<div class="agent-grid">{"".join(cards)}</div>', current="/agents", refresh=refresh, signed_in=signed_in)


def page(title, content, current=None, summary="", refresh=False, signed_in=False, access=False):
    reload = '<meta http-equiv="refresh" content="2;url=/agents">' if refresh else ""
    links = "".join(
        f'<a class="nav-item" href="{href}" data-testid="portal.navegacion.{testid}"{" aria-current=page" if href == current else ""}>{icon(symbol)}{label}</a>'
        for href, label, symbol, testid in (("/", "Tableros", "grid", "tableros"), ("/agents", "Agentes", "agents", "agentes"))
    )
    logout = ""
    if signed_in:
        logout = f'''<form action="/logout" method="post">
            <button type="submit" class="action danger nav-logout" data-testid="portal.navegacion.cerrar-sesion">
                {icon("power")}Cerrar sesión</button></form>'''
    navigation = "" if access else f'<nav class="navigation" aria-label="Navegación principal" data-testid="portal.navegacion">{links}</nav>'
    subtitle = f'<p class="summary">{escape(summary)}</p>' if summary else ""
    shortcut = action_link("#alta", "Añadir proyecto", "plus", "primary") if current == "/" else ""
    heading = "" if access else f'<div class="page-title"><h1>{escape(title)}</h1>{subtitle}{shortcut}</div>'
    main_class = "shell access" if access else "shell"
    mark = engine.brand_uri()
    brand = f'<img class="brand-mark" src="{mark}" alt=""><span>Workflow <strong>Board</strong></span>'
    brand = f'<div class="brand">{brand}</div>' if access else f'<a class="brand" href="/">{brand}</a>'
    return f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">{reload}<title>{escape(title)} · Workflow Board</title>
    <link rel="icon" type="image/svg+xml" href="{mark}">
    {engine.MOBILE_LINKS}
    <style>{PORTAL_STYLE}</style></head>
    <body>{engine.ui_icons()}<header class="topbar"><div class="shell">{brand}{logout}{navigation}</div></header>
    <main class="{main_class}">{heading}{engine.NOTIFICATIONS if signed_in and current == "/" else ""}{content}</main>
    <footer class="version">Workflow Board {escape(engine.BOARD_VERSION)}</footer></body></html>'''


def message_page(title, message="", signed_in=False):
    details = f"<pre>{escape(message)}</pre>" if message else ""
    return page(title, f'<section class="card error-panel">{details}'
                f'{action_link("/", "Volver a tableros", "back", "primary")}</section>', signed_in=signed_in)


def login_page(status):
    feedback = {
        401: '<p class="feedback failed" role="alert" id="access-error" data-testid="acceso.formulario.error">Usuario o contraseña incorrectos.</p>',
        429: '<p class="feedback waiting" role="alert" id="access-error" data-testid="acceso.formulario.espera">Demasiados intentos. Espera antes de volver a intentarlo.</p>',
    }
    return page("Iniciar sesión", f'''<section class="card access-panel">
        <h1 data-testid="acceso.formulario.titulo">Iniciar sesión</h1>
        {feedback.get(status, "")}
        <form class="form-stack" action="/login" method="post">
            <label for="username" data-testid="acceso.formulario.usuario">Usuario</label>
            <input id="username" name="username" required autocomplete="username"
                {'autofocus aria-describedby="access-error"' if status in feedback else ''}>
            <label for="password" data-testid="acceso.formulario.contrasena">Contraseña</label>
            <input id="password" name="password" type="password" required autocomplete="current-password">
            <button type="submit" class="action primary" data-testid="acceso.formulario.entrar">Iniciar sesión</button>
        </form></section>''', access=True)


class SessionStore:
    def __init__(self, root, credentials, clock):
        directory = root / ".portal"
        directory.mkdir(mode=0o700, exist_ok=True)
        if os.name == "posix":
            directory.chmod(0o700)
        self.path = directory / "sessions.sqlite3"
        self.clock = clock
        with closing(sqlite3.connect(self.path)) as db, db:
            if os.name == "posix":
                self.path.chmod(0o600)
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS credential (id INTEGER PRIMARY KEY, salt BLOB, verifier BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (digest BLOB PRIMARY KEY, expires REAL NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS sessions_expires ON sessions (expires)")
            row = db.execute("SELECT salt, verifier FROM credential WHERE id = 1").fetchone()
            if row is None or not secrets.compare_digest(self.derive(credentials, row[0]), row[1]):
                salt = secrets.token_bytes(16)
                db.execute("REPLACE INTO credential VALUES (1, ?, ?)", (salt, self.derive(credentials, salt)))
                db.execute("DELETE FROM sessions")
            db.execute("DELETE FROM sessions WHERE expires <= ?", (self.clock(),))

    @staticmethod
    def derive(credentials, salt):
        return hashlib.scrypt(credentials, salt=salt, n=2**14, r=8, p=1, dklen=32)

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode()).digest()

    def issue(self):
        token = secrets.token_urlsafe(32)
        now = self.clock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            db.execute("INSERT INTO sessions VALUES (?, ?)", (self.digest(token), now + SESSION_LENGTH))
        return token

    def valid(self, token):
        if not token:
            return False
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT expires FROM sessions WHERE digest = ?", (self.digest(token),)).fetchone()
        return row is not None and row[0] > self.clock()

    def revoke(self, token):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM sessions WHERE digest = ?", (self.digest(token),))


def session_cookie(token="", max_age=SESSION_LENGTH):
    return f"{SESSION_COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age={max_age}"


class Throttle:
    """Wrong passwords by client address: after `allowed` of them in `lockout` seconds, that address waits."""

    def __init__(self, allowed=FAILURES_ALLOWED, lockout=LOCKOUT, clock=time.monotonic):
        self.allowed, self.lockout, self.clock = allowed, lockout, clock
        self.failures, self.lock = {}, threading.Lock()

    def attempt(self, address, valid):
        with self.lock:
            now = self.clock()
            if len(self.failures) > 10_000:
                self.failures = {key: value for key, value in self.failures.items() if value[1] + self.lockout > now}
            count, since = self.failures.get(address, (0, now))
            left = since + self.lockout - now
            if left > 0 and count >= self.allowed:
                return int(left) + 1
            if valid:
                self.failures.pop(address, None)
            else:
                self.failures[address] = (count + 1, since) if left > 0 else (1, now)
            return 0


def credential_bytes(username, password):
    return json.dumps([username, password]).encode()


def handler(catalog, origins, password, lan=None, proxies=(), throttle=None, *, username="board", clock=time.time):
    throttle = throttle or Throttle()
    proxies = {ip_address(item) for item in proxies}
    credentials = credential_bytes(username, password)
    sessions = SessionStore(catalog.root, credentials, clock) if lan is None else None
    expected = hashlib.sha256(credentials).digest()
    origins_by_host = {urlsplit(origin).netloc.lower(): origin for origin in origins}

    subject = os.environ.get("WORKFLOW_BOARD_PUSH_CONTACT") or next(iter(origins))
    notifications = push.Notifications(sessions, subject) if sessions else None

    class Handler(BaseHTTPRequestHandler):
        notifier = notifications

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

        def reply(self, status, body="", *, kind="text/html; charset=utf-8", **headers):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(status)
            self.headers_for(kind, len(data))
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

        def session_token(self):
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
            except CookieError:
                return ""
            if SESSION_COOKIE in cookie:
                token = cookie[SESSION_COOKIE].value
                if re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
                    return token
            return ""

        def show_login(self, status=200, **headers):
            self.reply(status, login_page(status), Content_Security_Policy=PORTAL_CSP, **headers)

        def login(self):
            if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                return self.reply(415)
            fields = parse_qs(self.body().decode("utf-8"), max_num_fields=2)
            supplied = credential_bytes(fields.get("username", [""])[0], fields.get("password", [""])[0])
            valid = secrets.compare_digest(expected, hashlib.sha256(supplied).digest())
            if wait := throttle.attempt(self.client(), valid):
                return self.show_login(429, Retry_After=str(wait))
            if not valid:
                return self.show_login(401)
            return self.reply(303, Location="/", Set_Cookie=session_cookie(sessions.issue()))

        def do_GET(self):
            self.dispatch()

        def do_POST(self):
            self.dispatch()

        def dispatch(self):
            origin = origins_by_host.get(self.headers.get("Host", "").lower())
            if origin is None:
                return self.reply(421)
            if self.command == "POST" and self.headers.get("Origin") != origin:
                return self.reply(403)
            if lan is not None and ip_address(self.client_address[0]) not in lan:
                return self.reply(403)
            path = urlsplit(self.path).path
            signed_in = False
            try:
                # Home-screen installers fetch icons and the manifest without session cookies.
                if self.command == "GET" and path in PUBLIC_ASSETS:
                    return self.reply(200, engine.PAGE.with_name(path[1:]).read_bytes(), kind=PUBLIC_ASSETS[path])
                match = re.fullmatch(rf"/boards/({PROJECT})(/.*)", path)
                if sessions is not None:
                    token = self.session_token()
                    signed_in = sessions.valid(token)
                    if path == "/login":
                        if signed_in:
                            return self.reply(303, Location="/")
                        if self.command == "POST":
                            return self.login()
                        return self.show_login()
                    if not signed_in:
                        if self.command == "GET" and path == "/":
                            return self.show_login()
                        if self.command == "GET" and (path == "/agents" or match and match[2] == "/"):
                            return self.reply(303, Location="/login")
                        return self.reply(401)
                    if self.command == "POST" and path == "/logout":
                        sessions.revoke(token)
                        return self.reply(303, Location="/login", Set_Cookie=session_cookie(max_age=0))
                if path.startswith("/push/"):
                    if not notifications:
                        return self.reply(200, "{}", kind="application/json") if self.command == "GET" else self.reply(404)
                    try:
                        if self.command == "GET" and path == "/push/key":
                            result = {"publicKey": notifications.identity()["publicKey"]}
                        elif self.command == "POST":
                            fields = parse_qs(self.body().decode("utf-8"))
                            result = notifications.configure(token, path[6:], json.loads(fields["subscription"][0]))
                        else:
                            return self.reply(404)
                    except (ValueError, KeyError, RecursionError):
                        return self.reply(400)
                    except (OSError, subprocess.SubprocessError):
                        return self.reply(503)
                    return self.reply(200, json.dumps(result), kind="application/json")
                if match:
                    return self.proxy(match[1], match[2])
                if self.command == "GET" and path == "/":
                    local_form = parse_qs(urlsplit(self.path).query).get("tipo") == ["local"]
                    return self.reply(200, dashboard(catalog, signed_in=signed_in, local_form=local_form))
                if path == "/agents" and self.command == "GET":
                    return self.reply(200, agents_page(catalog.agents, signed_in=signed_in),
                                      Content_Security_Policy=PORTAL_CSP)
                if self.command == "POST" and path.startswith("/agents/"):
                    return self.agent_action(path)
                if self.command == "POST":
                    return self.project_action(path, signed_in)
                return self.reply(404)
            except sqlite3.Error:
                return self.reply(503)
            except (ValueError, engine.WorkflowError, subprocess.SubprocessError, OSError) as error:
                if path == "/login":
                    return self.reply(400)
                return self.reply(409, message_page("No se pudo completar la operación", str(error),
                                                    signed_in=signed_in))

        def body(self):
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get("Transfer-Encoding") or not 0 <= length <= MAX_BODY:
                raise ValueError("Tamaño de solicitud no válido.")
            return self.rfile.read(length)

        def project_action(self, path, signed_in=False):
            form = parse_qs(self.body().decode("utf-8"))
            fields = {key: values[0] for key, values in form.items()}
            if path == "/projects":
                try:
                    catalog.add(fields.get("name", ""), fields.get("remote", ""), fields.get("origin", "remote"))
                except (ValueError, engine.WorkflowError, subprocess.SubprocessError, OSError) as error:
                    if fields.get("origin") != "local":
                        raise
                    return self.reply(409, dashboard(catalog, signed_in=signed_in, local_form=True,
                                                     error=str(error), name_value=fields.get("name", "")))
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
    username = os.environ.pop("WORKFLOW_BOARD_USER", "board")
    password = os.environ.pop("WORKFLOW_BOARD_PASSWORD", "")
    if args.allow_unauthenticated_from is not None and not args.cert:
        parser.error("--allow-unauthenticated-from requires direct HTTPS with --cert and --key")
    if args.allow_unauthenticated_from is None and len(password) < 16:
        parser.error("Set WORKFLOW_BOARD_PASSWORD to a strong password of at least 16 characters")
    if args.allow_unauthenticated_from is None and (not username.strip() or "\n" in username or "\r" in username):
        parser.error("Set WORKFLOW_BOARD_USER to a non-empty user name on a single line")
    workflows = {}
    for folder in args.workflow:
        if folder.name in workflows:
            parser.error("Workflow folder names must be distinct")
        engine.Manifest(folder.resolve())
        workflows[folder.name] = folder.resolve()
    catalog = Catalog(args.data, workflows)
    with ThreadingHTTPServer((args.bind, args.port),
                             handler(catalog, origins, password, args.allow_unauthenticated_from,
                                     args.trusted_proxy, username=username)) as server:
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(args.cert, args.key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        if server.RequestHandlerClass.notifier:
            server.RequestHandlerClass.notifier.start(catalog)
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
    except (engine.WorkflowError, OSError, ValueError, sqlite3.Error) as error:
        sys.exit(str(error))
