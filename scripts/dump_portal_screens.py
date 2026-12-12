"""Capture the portal login states against a temporary HTTPS instance."""

import argparse
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/feature-board/skills/feature-board/scripts"))
portal = importlib.import_module("board-server")
FEATURE = "sesion-persistente-portal"
FRAMES = (
    "acceso/inicial",
    "acceso/credenciales-incorrectas",
    "acceso/espera",
    "portal/instancias-con-sesion",
    "portal/agentes-con-sesion",
)
LOGOUT_FEATURE = "cerrar-sesion-rojo"
LOGOUT_FRAMES = (
    "navegacion-portal/reposo",
    "navegacion-portal/hover-foco",
    "navegacion-portal/estrecho",
)
LOGOUT_BUTTON = "portal.navegacion.cerrar-sesion"
SIZES = {"default": 960, "stress": 320, "before-mobile": 429, "after-mobile": 431,
         "before-tablet": 759, "after-tablet": 761, "large-text": 960,
         "desktop": 1440, "narrow": 390}
FEATURES = {
    FEATURE: (FRAMES, tuple(size for size in SIZES if size not in ("desktop", "narrow"))),
    LOGOUT_FEATURE: (LOGOUT_FRAMES, ("default", "stress", "desktop", "narrow")),
}
ELEMENTS = """nodes => nodes.map(node => {
    const rect = node.getBoundingClientRect();
    const text = node.innerText.trim();
    const clipsVertically = getComputedStyle(node).overflowY !== 'visible';
    return {
        id: node.dataset.testid,
        label: text,
        frame: [rect.x, rect.y, rect.width, rect.height],
        truncated: node.scrollWidth > node.clientWidth + 1 ||
                   (clipsVertically && node.scrollHeight > node.clientHeight + 1)
    };
})"""


def openssl():
    executable = os.environ.get("OPENSSL") or shutil.which("openssl")
    if executable:
        return executable
    if git := shutil.which("git"):
        bundled = Path(git).resolve().parents[1] / "usr/bin/openssl.exe"
        if bundled.is_file():
            return str(bundled)
    raise RuntimeError("El screen dump necesita OpenSSL. Indica su ruta con OPENSSL.")


@contextmanager
def serve(root, password):
    cert = root / "cert.pem"
    key = root / "key.pem"
    subprocess.run([openssl(), "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key),
                    "-out", str(cert), "-days", "1", "-nodes", "-subj", "/CN=localhost",
                    "-addext", "subjectAltName=IP:127.0.0.1"], check=True, capture_output=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    catalog = portal.Catalog(root / "state", {})
    agents = catalog.agents
    with portal.ThreadingHTTPServer(("127.0.0.1", 0), None) as server:
        origin = f"https://127.0.0.1:{server.server_port}"
        server.RequestHandlerClass = portal.handler(catalog, [origin], password)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            with patch.object(agents, "status", side_effect=lambda name: (
                ("", "Listo") if name == "codex" else ("", "Sin instalar")
            )), patch.object(agents, "executable", side_effect=lambda name: name if name == "codex" else None):
                yield origin
        finally:
            server.shutdown()
            worker.join()


def submit(page, password, expected_status):
    page.get_by_label("Usuario", exact=True).fill("board")
    page.get_by_label("Contraseña", exact=True).fill(password)
    with page.expect_response(lambda response: response.url.endswith("/login")
                              and response.request.method == "POST") as result:
        page.get_by_test_id("acceso.formulario.entrar").click()
    actual = result.value.status
    if actual != expected_status:
        raise RuntimeError(f"El formulario devolvió HTTP {actual}, se esperaba {expected_status}.")


def open_frame(page, origin, frame, password):
    page.goto(origin)
    if frame == "acceso/credenciales-incorrectas":
        submit(page, "incorrecta", 401)
    elif frame == "acceso/espera":
        for _ in range(portal.FAILURES_ALLOWED):
            submit(page, "incorrecta", 401)
        submit(page, "incorrecta", 429)
    elif frame.startswith("navegacion-portal/"):
        submit(page, password, 303)
        if frame == "navegacion-portal/hover-foco":
            page.get_by_test_id(LOGOUT_BUTTON).hover()
    elif frame.startswith("portal/"):
        submit(page, password, 303)
        if frame == "portal/agentes-con-sesion":
            page.get_by_role("link", name="Agentes", exact=True).click()


def capture(browser, root, output, feature, frame, size):
    width, height = SIZES[size], 900
    password = secrets.token_urlsafe(24)
    screen, state = frame.split("/")
    index = FEATURES[feature][0].index(frame) + 1
    name = f"{index:02}-{screen}-{state}" + ("" if size == "default" else f"-{size}")
    with tempfile.TemporaryDirectory(dir=root) as directory, serve(Path(directory), password) as origin:
        context = browser.new_context(ignore_https_errors=True, viewport={"width": width, "height": height})
        try:
            page = context.new_page()
            open_frame(page, origin, frame, password)
            if size == "large-text":
                page.evaluate("document.documentElement.style.zoom = 2")
            elements = page.get_by_test_id(re.compile(r"^(acceso\.|portal\.)")).evaluate_all(ELEMENTS)
            data = {"screen": screen, "state": state, "size": size,
                    "viewport": {"width": width, "height": height}, "elements": elements}
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=output / f"{name}.png", full_page=True)
            (output / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
            if frame == "navegacion-portal/hover-foco":
                page.mouse.move(0, 0)
                page.get_by_test_id(LOGOUT_BUTTON).focus()
                page.keyboard.press("Shift+Tab")
                page.keyboard.press("Tab")
                page.screenshot(path=output / f"{name}-foco.png", full_page=True)
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feature", choices=list(FEATURES))
    parser.add_argument("--frame", choices=FRAMES + LOGOUT_FRAMES)
    parser.add_argument("--size", choices=SIZES)
    args = parser.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.exit(2, "Instala Playwright según ENVIRONMENT.md para ejecutar el screen dump.\n")
    output = ROOT / "docs" / "features" / args.feature / "screenshots"
    all_frames, all_sizes = FEATURES[args.feature]
    if args.frame and args.frame not in all_frames:
        parser.error(f"El marco {args.frame} no pertenece a {args.feature}.")
    if args.size and args.size not in all_sizes:
        parser.error(f"El tamaño {args.size} no pertenece a {args.feature}.")
    frames = (args.frame,) if args.frame else all_frames
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as directory:
        browser = playwright.chromium.launch(executable_path=os.environ.get("PORTAL_CHROMIUM"))
        try:
            for frame in frames:
                sizes = (args.size,) if args.size else all_sizes
                for size in sizes:
                    capture(browser, directory, output, args.feature, frame, size)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
