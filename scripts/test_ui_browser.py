"""Cross-screen checks using the production templates and an isolated project."""
import os
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from playwright.sync_api import sync_playwright

from render_ui_catalog import portal, render
from dump_portal_screens import ELEMENTS

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "../project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard
from dump_portal_screens import openssl


class VisualSystem(HttpBoard, BoardCase):
    def test_TECH_dump_measures_visible_clipped_geometry(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 400, "height": 400})
            page.set_content('''<style>body { margin: 0 } #outer { position: absolute; left: 20px;
                top: 20px; width: 100px; height: 100px; overflow: hidden }
                #inner { width: 200px; height: 200px; overflow: auto }
                #content { width: 240px; height: 240px }
                #control { position: absolute; left: 80px; top: 80px; width: 60px; height: 60px }</style>
                <div id="outer"><div id="inner" data-testid="scroller"><div id="content" data-testid="content"></div></div></div>
                <div id="control" data-testid="control"></div>''')
            boxes = {item['id']: item['frame'] for item in page.locator('[data-testid]').evaluate_all(ELEMENTS)}
            self.assertEqual(boxes['content'], [20, 20, 100, 100])
            self.assertEqual(boxes['control'], [80, 80, 60, 60])
            # Scrollable content remains reachable. Clipping the same content
            # without a scrollbar must still be reported as truncation.
            scroller = page.locator("#inner")
            measure = "nodes => (" + ELEMENTS + ")(nodes)[0]"
            measured = scroller.evaluate_all(measure)
            self.assertTrue(measured["scrollX"] and measured["scrollY"])
            self.assertFalse(measured["truncated"])
            scroller.evaluate("e => e.style.overflow = 'hidden'")
            self.assertTrue(scroller.evaluate_all(measure)["truncated"])
            # A real overlap remains in the measured visible rectangles.
            self.assertGreater(min(boxes['content'][0] + boxes['content'][2], boxes['control'][0] + boxes['control'][2]) - max(boxes['content'][0], boxes['control'][0]), 1)
            self.assertGreater(min(boxes['content'][1] + boxes['content'][3], boxes['control'][1] + boxes['control'][3]) - max(boxes['content'][1], boxes['control'][1]), 1)
            page.evaluate("document.querySelector('#content').style.transform = 'translateY(-300px)'")
            hidden = page.locator('[data-testid="content"]').evaluate_all(ELEMENTS)[0]['frame']
            self.assertEqual(hidden[3], 0)
            browser.close()

    def test_OPE_004_OPE_002_local_project_creation_and_open(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run([openssl(), "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key),
                            "-out", str(cert), "-days", "1", "-nodes", "-subj", "/CN=localhost",
                            "-addext", "subjectAltName=IP:127.0.0.1"], check=True, capture_output=True)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            catalog = portal.Catalog(root / "state", {"feature-flow": Path(os.environ["FEATURE_FLOW_DIR"])})
            with portal.ThreadingHTTPServer(("127.0.0.1", 0), None) as server:
                origin = f"https://127.0.0.1:{server.server_port}"
                server.RequestHandlerClass = portal.handler(catalog, [origin], "test-password")
                server.socket = tls.wrap_socket(server.socket, server_side=True)
                worker = threading.Thread(target=server.serve_forever)
                worker.start()
                try:
                    with patch.object(catalog.agents, "executable", return_value="codex"), sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        page = browser.new_page(ignore_https_errors=True, viewport={"width": 320, "height": 850})
                        page.goto(origin)
                        page.get_by_label("Usuario", exact=True).fill("board")
                        page.get_by_label("Contraseña", exact=True).fill("test-password")
                        page.get_by_test_id("acceso.formulario.entrar").click()
                        page.get_by_role("link", name="Proyecto local", exact=True).focus()
                        links = page.get_by_test_id("portal.alta.tipo").get_by_role("link")
                        self.assertEqual(links.evaluate_all("els => els.map(el => getComputedStyle(el).textDecorationLine)"), ["none", "none"])
                        self.assertTrue(page.get_by_role("link", name="Proyecto local", exact=True).evaluate("el => el === document.activeElement"))
                        page.keyboard.press("Enter")
                        field = page.get_by_test_id("portal.alta.nombre-local")
                        field.fill("mi-proyecto")
                        page.get_by_test_id("portal.alta.crear-local").click()
                        card = page.get_by_test_id("portal.proyecto-local.ficha")
                        self.assertTrue(card.get_by_test_id("portal.proyecto-local.origen").is_visible())
                        self.assertEqual(card.locator('[name="push"]').count(), 0)
                        self.assertEqual(card.locator('[action$="/refresh"]').count(), 0)
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
                        page.get_by_role("link", name="Proyecto local", exact=True).click()
                        page.get_by_test_id("portal.alta.nombre-local").fill("MI-PROYECTO")
                        page.get_by_test_id("portal.alta.crear-local").click()
                        self.assertTrue(page.get_by_test_id("portal.alta.error-local").is_visible())
                        page.evaluate("document.documentElement.style.fontSize = '200%'")
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
                        page.get_by_test_id("portal.proyecto-local.levantar").click()
                        self.assertIsNotNone(catalog.active("mi-proyecto"))
                        page.goto(origin + "/boards/mi-proyecto/")
                        page.get_by_role("button", name="Crear brief").wait_for(timeout=6000)
                        browser.close()
                finally:
                    server.shutdown()
                    worker.join()
                    info = catalog.active("mi-proyecto")
                    if info:
                        import urllib.request
                        request = urllib.request.Request(f'http://127.0.0.1:{info["port"]}/api/close', data=b'{"mode":"now"}',
                                                         headers={"X-Board-Token": info["token"], "Content-Type": "application/json"})
                        from http.client import RemoteDisconnected
                        try:
                            urllib.request.urlopen(request, timeout=10).close()
                        except RemoteDisconnected:
                            self.assertFalse(portal.engine.alive(info))

    def test_OPE_002_return_only_when_hosted_board_is_closed(self):
        root = "https://panel.test/boards/example/"
        closed = False
        snapshot = self.board.snapshot()

        def serve(route):
            url = route.request.url
            if url == root:
                return route.fulfill(content_type="text/html", body=portal.engine.board_html())
            if url == "https://panel.test/":
                return route.fulfill(content_type="text/html", body="<h1>Tableros</h1>")
            if url == root + "api/state":
                return route.fulfill(status=404) if closed else route.fulfill(json=snapshot)
            if url == root + "api/close":
                return route.fulfill(json={**snapshot, "closing": "idle"})
            return route.fulfill(status=503)

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.route("**/*", serve)
            page.add_init_script("window.EventSource = class { constructor() { window.stream = this; } }")
            page.goto(root)
            with page.expect_response(root + "api/state"):
                page.evaluate("stream.onerror()")
            self.assertEqual(page.url, root)
            page.locator("#close-board").click()
            page.locator('[data-close="idle"]').click()
            page.locator("#cancel-close").wait_for()
            self.assertEqual(page.url, root)
            closed = True
            page.evaluate("stream.onerror()")
            page.wait_for_url("https://panel.test/")
            self.assertEqual(page.locator("h1").inner_text(), "Tableros")
            browser.close()

    def test_components(self):
        self.artifact_fixture()
        self.serve()
        catalog = Mock(workflows={})
        catalog.projects.return_value = [("example", dict(remote="team/" + "a" * 100, branches=["main"]))]
        catalog.active.return_value = None
        catalog.agents.view.return_value = None
        catalog.agents.status.return_value = ("", "Sin instalar")
        catalog.agents.executable.return_value = None
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.set_default_timeout(5000)
            page.route("https://**/*", lambda route: route.abort())

            def check_widths(has_version=True):
                for width in (320, 390, 430, 640, 760, 1440):
                    page.set_viewport_size({"width": width, "height": 850})
                    if has_version:
                        footer = page.locator("body > .version")
                        self.assertTrue(footer.evaluate("""el => {
                            const rect = el.getBoundingClientRect();
                            if (document.querySelector('.topbar, #views')) {
                                return getComputedStyle(el).position === "static" &&
                                    rect.top >= document.querySelector("main").getBoundingClientRect().bottom;
                            }
                            return getComputedStyle(el).position === "fixed" &&
                                rect.right === innerWidth - 12 && rect.bottom === innerHeight - 6;
                        }"""), page.title())
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width, page.title())
                    self.assertTrue(page.evaluate("""[...document.querySelectorAll('use')].every(
                        icon => document.querySelector(icon.getAttribute('href')))"""))

            for html in (portal.login_page(200), portal.dashboard(catalog, True),
                         portal.agents_page(catalog.agents, True), render()):
                page.set_content(html)
                check_widths(has_version="<footer" in html)
                if page.locator(".project-tools").count():
                    delete = page.get_by_role("button", name="Borrar proyecto example")
                    delete.click()
                    dialog = page.get_by_role("dialog", name="¿Borrar example?")
                    self.assertTrue(dialog.is_visible())
                    self.assertTrue(dialog.get_by_text("Cancelar").evaluate("el => el === document.activeElement"))
                    dialog.locator("input").fill("example")
                    page.keyboard.press("Escape")
                    self.assertTrue(delete.evaluate("el => el === document.activeElement"))
                    delete.click()
                    self.assertEqual(dialog.locator("input").input_value(), "")
                    dialog.get_by_text("Cancelar").click()
                    self.assertFalse(dialog.is_visible())
            page.locator("#confirm").click()
            page.keyboard.press("Escape")
            self.assertTrue(page.locator("#confirm").evaluate("el => el === document.activeElement"))
            page.locator(".chip").first.click()
            page.locator(".tab").last.click()
            page.locator("#detail .trail").wait_for()
            page.keyboard.press("Escape")
            style = """el => { const s = getComputedStyle(el);
                return [s.fontSize, s.borderRadius, s.minHeight, s.color, s.backgroundColor]; }"""
            danger = page.locator("#confirm").evaluate(style)
            self.assertEqual(danger[:3], ["13px", "8px", "40px"])
            page.goto(self.base + "/?t=t")
            page.locator(".chip").first.wait_for()
            page.locator("#close-board").click()
            page.locator("#dialog[open]").wait_for()
            page.keyboard.press("Escape")
            self.assertTrue(page.locator("#close-board").evaluate("el => el === document.activeElement"))
            check_widths()
            self.assertEqual(page.locator("#bot-stop").evaluate(style), danger)
            page.locator(".chip").first.click()
            page.locator("#panel.open").wait_for()
            check_widths()
            page.locator("#p-close").click()
            self.assertEqual(page.locator("#bot-open").evaluate(style)[3], "rgb(105, 202, 255)")
            page.locator("#bot-open").click()
            page.locator("#bot.open").wait_for()
            check_widths()
            browser.close()


if __name__ == "__main__":
    unittest.main()
