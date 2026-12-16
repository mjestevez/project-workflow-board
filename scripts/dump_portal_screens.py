"""Dump the portal's screens for a feature's visual review, against a temporary HTTPS instance.

The script is the same for every feature: what to capture lives in the feature's `screens.json`, which the implementer
prepares for the visual validator:

    {"sizes": ["default", "stress", "desktop"],
     "frames": [{"frame": "navegacion-portal/hover", "steps": [{"login": "ok"}, {"hover": "portal.navegacion.salir"}]}]}

Optional heights by size in "heights" default to 900. Sizes are names of SIZES (or `"widths": {"name": px}` for others); `large-text` doubles the text. Steps, in order,
from the portal's root: `{"login": "ok" | "wrong", "status": 303, "times": N | "allowed"}` submits the login form,
`{"goto": "/path"}`, `{"click" | "hover" | "focus": "<data-testid>"}`, `{"link": "<link name>"}`,
`{"press": "<key>"}` and `{"mouse": [x, y]}`. A frame's "portal" references a fixture with installed agent
names, project configurations, active board details and simulated agent views.
"""

import argparse
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
from contextlib import ExitStack
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/feature-board/skills/feature-board/scripts"))
portal = importlib.import_module("board-server")
SIZES = {"default": 960, "stress": 320, "before-mobile": 429, "after-mobile": 431,
         "before-tablet": 759, "after-tablet": 761, "large-text": 960,
         "desktop": 1440, "narrow": 390}
ELEMENTS = """nodes => nodes.filter((node, index, all) => {
    const style = getComputedStyle(node);
    return !node.closest("details:not([open])") && node.getClientRects().length && style.visibility !== "hidden" && all.findIndex(other => other.dataset.testid === node.dataset.testid && other.getClientRects().length && getComputedStyle(other).visibility !== "hidden") === index;
}).map(node => {
    const rect = node.getBoundingClientRect();
    let left = rect.left, top = rect.top, right = rect.right, bottom = rect.bottom;
    // Measure what is painted through each clipping ancestor, including nested scrollers.
    // Keep unclipped axes intact so real off-screen content remains detectable.
    for (let parent = node.parentElement; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        const clipX = ['auto', 'scroll', 'hidden', 'clip', 'overlay'].includes(style.overflowX);
        const clipY = ['auto', 'scroll', 'hidden', 'clip', 'overlay'].includes(style.overflowY);
        if (!clipX && !clipY) continue;
        const box = parent.getBoundingClientRect();
        const scaleX = parent.offsetWidth ? box.width / parent.offsetWidth : 1;
        const scaleY = parent.offsetHeight ? box.height / parent.offsetHeight : 1;
        const x = box.left + parent.clientLeft * scaleX;
        const y = box.top + parent.clientTop * scaleY;
        if (clipX) { left = Math.max(left, x); right = Math.min(right, x + parent.clientWidth * scaleX); }
        if (clipY) { top = Math.max(top, y); bottom = Math.min(bottom, y + parent.clientHeight * scaleY); }
    }
    const text = (node.innerText || node.textContent || "").trim();
    // User-scrollable regions expose their contents. Record both axes separately
    // so the reviewer can distinguish a scroller from inaccessible clipping.
    const style = getComputedStyle(node);
    const scrollable = axis => ['auto', 'scroll', 'overlay'].includes(axis);
    const wide = node.scrollWidth > node.clientWidth + 1;
    const tall = node.scrollHeight > node.clientHeight + 1;
    return {
        id: node.dataset.testid,
        label: text,
        frame: [left, top, Math.max(0, right - left), Math.max(0, bottom - top)],
        scrollX: wide && scrollable(style.overflowX),
        scrollY: tall && scrollable(style.overflowY),
        truncated: (wide && !scrollable(style.overflowX)) ||
                   (tall && ['hidden', 'clip'].includes(style.overflowY))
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
def serve(root, password, fixture=None):
    cert = root / "cert.pem"
    key = root / "key.pem"
    subprocess.run([openssl(), "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key),
                    "-out", str(cert), "-days", "1", "-nodes", "-subj", "/CN=localhost",
                    "-addext", "subjectAltName=IP:127.0.0.1"], check=True, capture_output=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    workflow = os.environ.get("FEATURE_FLOW_DIR")
    catalog = portal.Catalog(root / "state", {"feature-flow": Path(workflow)} if workflow else {})
    fixture = fixture or {}
    installed = fixture.get("installed", ["codex"])
    for name, config in fixture.get("projects", {}).items():
        folder = catalog.project(name)
        folder.mkdir()
        portal.engine.write_json(folder / "project.json", config)
    agents = catalog.agents
    with portal.ThreadingHTTPServer(("127.0.0.1", 0), None) as server:
        origin = f"https://127.0.0.1:{server.server_port}"
        server.RequestHandlerClass = portal.handler(catalog, [origin], password)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(type(agents), "supported", True))
                stack.enter_context(patch.object(agents, "status", side_effect=lambda name: (
                    "", "Listo" if name in installed else "Sin instalar")))
                stack.enter_context(patch.object(agents, "executable", side_effect=lambda name:
                                                 name if name in installed else None))
                stack.enter_context(patch.object(catalog, "active", side_effect=fixture.get("active", {}).get))
                for method in ("start", "cancel", "submit"):
                    stack.enter_context(patch.object(agents, method))
                if "views" in fixture:
                    stack.enter_context(patch.object(agents, "view", side_effect=fixture["views"]))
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


def run_steps(page, origin, steps, password):
    page.goto(origin)
    for step in steps:
        if "login" in step:
            times = step.get("times", 1)
            times = portal.FAILURES_ALLOWED if times == "allowed" else int(times)
            status = step.get("status", 303 if step["login"] == "ok" else 401)
            for _ in range(times):
                submit(page, password if step["login"] == "ok" else "incorrecta", status)
        elif "goto" in step:
            page.goto(origin + step["goto"])
        elif "click" in step:
            page.get_by_test_id(step["click"]).first.click()
        elif "click_selector" in step:
            page.locator(step["click_selector"]).first.click()
        elif "fill_selector" in step:
            page.locator(step["fill_selector"]).fill(step["value"])
        elif "fill" in step:
            page.get_by_test_id(step["fill"]["id"]).fill(step["fill"]["value"])
        elif "wait" in step:
            page.get_by_test_id(step["wait"]).first.wait_for()
        elif "hover" in step:
            page.get_by_test_id(step["hover"]).hover()
        elif "focus" in step:
            page.get_by_test_id(step["focus"]).focus()
        elif "link" in step:
            page.get_by_role("link", name=step["link"], exact=True).click()
        elif "press" in step:
            page.keyboard.press(step["press"])
        elif "mouse" in step:
            page.mouse.move(*step["mouse"])
        else:
            raise ValueError(f"Paso desconocido en screens.json: {step}")


@contextmanager
def board_fixture(config):
    # The board's own isolated repository/server fixture provides real HTTP routes.
    original_argv = sys.argv[:]
    sys.argv = [str(ROOT / "scripts/test_feature_board.py"), os.environ.get("FEATURE_FLOW_DIR", "/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow")]
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        fixtures = importlib.import_module("test_feature_board")
    finally:
        sys.argv = original_argv
    class Fixture(fixtures.HttpBoard, fixtures.BoardCase):
        pass
    case = Fixture()
    case.setUp()
    try:
        if config.get("empty"):
            case.write_index([])
            case.git("add", fixtures.INDEX)
            case.git("commit", "-m", "test: empty backlog")
        if "artifacts" in config:
            case.artifact_fixture(**config["artifacts"])
        if "bot" in config:
            case.board.bot.save({**case.board.bot.current(), **config["bot"]})
        if "statuses" in config or "features" in config:
            snapshot = case.board.snapshot
            def fixture_snapshot():
                state = snapshot()
                for feature in state["features"]:
                    feature.update(config.get("features", {}).get(feature["id"], {}))
                    if feature["id"] in config.get("statuses", {}):
                        feature["status"] = config["statuses"][feature["id"]]
                if "features" in config:
                    # Keep the header consistent with the simulated stage and queue.
                    tasks = state["features"]
                    state["settings"].update(active=sum(f["status"] == "working" for f in tasks),
                                             queue=[f["id"] for f in tasks if f.get("queue_position")])
                return state
            stack = patch.object(case.board, "snapshot", side_effect=fixture_snapshot)
            stack.start()
            case.addCleanup(stack.stop)
        case.serve()
        replies = config.get("replies", [])
        def execute(executor, prompt, schema, path, timeout, log, title="", resume=None, fields=(), **kwargs):
            if config.get("error"):
                raise fixtures.board_module.WorkflowError(config["error"])
            for response in replies:
                if response["contains"] in prompt:
                    return response["value"], "visual-session"
            return config["fallback"], "visual-session"
        with patch.object(fixtures.board_module, "execute", side_effect=execute):
            yield case.base + "/?t=t"
    finally:
        case.doCleanups()


def capture(browser, root, output, index, frame, size, width, fixtures, height=900):
    password = secrets.token_urlsafe(24)
    screen, state = frame["frame"].split("/")
    name = f"{index:02}-{screen}-{state}" + ("" if size == "default" else f"-{size}")
    with ExitStack() as stack:
        if "fixture" in frame:
            origin = stack.enter_context(board_fixture(fixtures[frame["fixture"]]))
        else:
            directory = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
            origin = stack.enter_context(serve(Path(directory), password, fixtures[frame["portal"]] if "portal" in frame else None))
        context = browser.new_context(ignore_https_errors=True, viewport={"width": width, "height": height}, reduced_motion=frame.get("reduced_motion", "reduce"))
        try:
            page = context.new_page()
            if "fixture" in frame:
                page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
                page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
                if "reject" in frame:
                    page.route("**/api/features/*/" + frame["reject"] + "?*",
                               lambda route: route.fulfill(status=409, json={"error": "No se pudo enviar. Vuelve a intentarlo."}))
            run_steps(page, origin, frame.get("steps", []), password)
            if size == "large-text":
                page.evaluate("document.documentElement.style.zoom = 2")
            page.wait_for_timeout(500)
            # A native modal makes everything outside it inert, including the card
            # that opened it. Only its foreground controls can collide with each other.
            modal = page.locator("dialog:modal")
            selector = "dialog:modal[data-testid], dialog:modal [data-testid]" if modal.count() else "[data-testid]"
            # A drawer paints over the board. Measure it independently of the
            # underlying surface, which has its own frames in the same dump.
            if not modal.count() and page.locator(".panel.open").count():
                panel = ".panel.bot.open" if page.locator(".panel.bot.open").count() else ".panel.open"
                selector = f"{panel}[data-testid], {panel} [data-testid]"
            elements = page.locator(selector).evaluate_all(ELEMENTS)
            data = {"screen": screen, "state": state, "size": size,
                    "viewport": {"width": width, "height": height}, "elements": elements}
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=output / f"{name}.png", full_page=True)
            (output / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
            for extra in frame.get("extra_captures", []):
                if extra.get("size") != size:
                    continue
                for label in extra.get("expand", []):
                    page.get_by_text(label, exact=True).click()
                if extra.get("scroll_to"):
                    page.get_by_test_id(extra["scroll_to"]).scroll_into_view_if_needed()
                page.screenshot(path=output / f"{name}-{extra['name']}.png", full_page=True)
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("feature")
    parser.add_argument("--frame", help="solo este marco (pantalla/estado)")
    parser.add_argument("--size", help="solo este tamaño")
    args = parser.parse_args()
    folder = ROOT / "docs" / "features" / args.feature
    try:
        plan = json.loads((folder / "screens.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Falta o no se puede leer {folder / 'screens.json'}: {error}\n")
    widths = {**SIZES, **plan.get("widths", {})}
    sizes = plan.get("sizes") or ["default", "stress"]
    unknown = [size for size in sizes if size not in widths]
    if unknown:
        parser.error(f"Tamaños sin anchura: {', '.join(unknown)}")
    frames = [(index, frame) for index, frame in enumerate(plan.get("frames", []), 1)
              if not args.frame or frame["frame"] == args.frame]
    if not frames:
        parser.error(f"Ningún marco de screens.json coincide con {args.frame or 'nada'}.")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.exit(2, "Instala Playwright según ENVIRONMENT.md para ejecutar el screen dump.\n")
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as directory:
        browser = playwright.chromium.launch(executable_path=os.environ.get("PORTAL_CHROMIUM"))
        try:
            for index, frame in frames:
                for size in ([args.size] if args.size else sizes):
                    capture(browser, directory, folder / "screenshots", index, frame, size, widths[size],
                            plan.get("fixtures", {}), plan.get("heights", {}).get(size, 900))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
