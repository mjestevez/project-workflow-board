"""Drive opt-in and a real Chromium worker with a synthetic push, without a remote push account."""
import json
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from render_ui_catalog import portal
from dump_portal_screens import board_fixture, openssl


class PushBrowser(unittest.TestCase):
    def test_device_controls_and_worker(self):
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
            root = Path(directory)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run([openssl(), "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key),
                            "-out", str(cert), "-days", "1", "-nodes", "-subj", "/CN=localhost",
                            "-addext", "subjectAltName=IP:127.0.0.1"], check=True, capture_output=True)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            with portal.ThreadingHTTPServer(("127.0.0.1", 0), None) as server:
                origin = f"https://127.0.0.1:{server.server_port}"
                server.RequestHandlerClass = portal.handler(portal.Catalog(root, {}), [origin], "test-password")
                server.socket = tls.wrap_socket(server.socket, server_side=True)
                worker = threading.Thread(target=server.serve_forever)
                worker.start()
                try:
                    browser = pw.chromium.launch(args=["--ignore-certificate-errors"])
                    page = browser.new_page(viewport={"width": 320, "height": 780}, permissions=["notifications"])
                    page.set_default_timeout(6000)
                    page.add_init_script("""let device;
                      PushManager.prototype.getSubscription = async () => device;
                      PushManager.prototype.subscribe = async options => device = {
                        endpoint:'https://web.push.apple.com/example', keys:{auth:'a'.repeat(22),p256dh:'B'+'x'.repeat(86)},
                        options, unsubscribe:async () => { device=null; }
                      };""")
                    page.goto(origin)
                    page.get_by_label("Usuario", exact=True).fill("board")
                    page.get_by_label("Contraseña", exact=True).fill("test-password")
                    page.get_by_test_id("acceso.formulario.entrar").click()
                    page.get_by_test_id("portal.navegacion").wait_for()
                    self.assertEqual(page.locator("#notifications").count(), 0)
                    board = origin + "/boards/demo/"
                    with board_fixture({}) as url:
                        snapshot = page.request.get(url.replace("/?t=t", "/api/state?t=t")).json()
                    page.route(board, lambda route: route.fulfill(content_type="text/html",
                               body=portal.engine.board_html(hosted=True)))
                    page.route(board + "api/state", lambda route: route.fulfill(json=snapshot))
                    page.route("https://cdn.jsdelivr.net/**", lambda route: route.abort())
                    page.add_init_script("window.EventSource = class {};")
                    page.goto(board)
                    menu = page.locator("#controls > #notification-menu")
                    activate = menu.get_by_text("Activar avisos", exact=True)
                    for width in (1440, 320):
                        page.set_viewport_size({"width": width, "height": 780})
                        for view in ("graph", "cards"):
                            page.locator(f'#views [data-view="{view}"]').click()
                            self.assertTrue(menu.is_hidden())
                        page.locator('#views [data-view="controls"]').click()
                        summary = menu.locator("summary")
                        summary.wait_for()
                        self.assertTrue(activate.is_hidden())
                        summary.click()
                        activate.wait_for()
                        if width == 1440:
                            summary.press("Enter")
                    cdp = page.context.new_cdp_session(page)
                    registrations = []
                    cdp.on("ServiceWorker.workerRegistrationUpdated", lambda event: registrations.extend(event["registrations"]))
                    cdp.send("ServiceWorker.enable")
                    page.get_by_text("Activar avisos", exact=True).click()
                    test = page.get_by_text("Probar aviso", exact=True)
                    test.wait_for()
                    notifier = server.RequestHandlerClass.notifier
                    self.assertEqual(len(notifier.devices()), 1)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
                    with patch.object(notifier, "deliver", return_value=True):
                        test.click()
                        page.get_by_text("Aviso de prueba enviado.").wait_for()
                    event = dict(project="demo", id="one", title="Tarea", reason="Respuesta pendiente")
                    cdp.send("ServiceWorker.deliverPushMessage", dict(origin=origin,
                             registrationId=registrations[-1]["registrationId"], data=json.dumps(event)))
                    page.wait_for_function("""async () => {
                        const [notice] = await (await navigator.serviceWorker.ready).getNotifications();
                        return notice?.title === "Respuesta pendiente" && notice.data.id === "one";
                    }""")
                    page.get_by_text("Desactivar avisos", exact=True).click()
                    page.get_by_text("Activar avisos", exact=True).wait_for()
                    self.assertEqual(notifier.devices(), [])
                    browser.close()
                finally:
                    server.shutdown()
                    worker.join()


if __name__ == "__main__":
    unittest.main()
