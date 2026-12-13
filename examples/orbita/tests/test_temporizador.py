import functools
import http.server
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class TemporizadorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(QuietHandler, directory=str(ROOT))
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/'

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.page = self.browser.new_page()
        self.page.clock.install()
        self.page.goto(self.url)
        self.time = self.page.get_by_test_id('temporizador.sesion.tiempo')
        self.main = self.page.get_by_test_id('temporizador.controles.principal')
        self.reset = self.page.get_by_test_id('temporizador.controles.reiniciar')

    def tearDown(self):
        self.page.close()

    def advance(self, seconds):
        self.page.clock.fast_forward(seconds * 1000)

    def assert_ready(self):
        self.assertEqual(self.time.inner_text(), '25:00')
        self.assertEqual(self.main.inner_text(), 'Iniciar')
        self.assertEqual(self.page.get_by_test_id('temporizador.sesion.completada').count(), 0)

    def test_TMP_001_start(self):
        self.assert_ready()
        self.main.click()
        self.advance(5)
        self.assertEqual(self.time.inner_text(), '24:55')
        self.assertEqual(self.main.inner_text(), 'Pausar')

    def test_TMP_002_pause_resume(self):
        self.main.click()
        self.advance(10)
        self.main.click()
        self.assertEqual(self.time.inner_text(), '24:50')
        self.assertEqual(self.main.inner_text(), 'Continuar')
        self.advance(30)
        self.assertEqual(self.time.inner_text(), '24:50')
        self.main.click()
        self.advance(5)
        self.assertEqual(self.time.inner_text(), '24:45')
        self.assertEqual(self.main.inner_text(), 'Pausar')

    def test_TMP_003_reset_all_states(self):
        self.reset.click()
        self.assert_ready()
        self.main.click()
        self.advance(3)
        self.reset.click()
        self.assert_ready()
        self.main.click()
        self.advance(3)
        self.main.click()
        self.reset.click()
        self.assert_ready()
        self.main.click()
        self.advance(1500)
        self.assertEqual(self.time.inner_text(), '00:00')
        self.reset.click()
        self.assert_ready()
        self.advance(5)
        self.assert_ready()

    def test_TMP_004_complete_and_restart(self):
        self.main.click()
        self.advance(1500)
        self.assertEqual(self.time.inner_text(), '00:00')
        self.assertEqual(self.page.get_by_test_id('temporizador.sesion.completada').inner_text(), 'Sesión completada')
        self.assertFalse(self.main.is_visible())
        self.advance(120)
        self.assertEqual(self.time.inner_text(), '00:00')
        self.reset.click()
        self.main.click()
        self.advance(1)
        self.assertEqual(self.time.inner_text(), '24:59')

    def test_TMP_005_responsive(self):
        for width, height in [(320, 844), (390, 844), (1440, 900)]:
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': height})
                self.page.reload()
                for state in ('ready', 'running', 'paused', 'complete'):
                    if state == 'running': self.main.click()
                    if state == 'paused': self.main.click()
                    if state == 'complete':
                        self.main.click()
                        self.advance(1500)
                    for element in (self.time, self.reset, self.page.get_by_test_id('temporizador.sesion.aro')):
                        self.assertTrue(element.is_visible())
                        box = element.bounding_box()
                        self.assertGreaterEqual(box['x'], 0)
                        self.assertLessEqual(box['x'] + box['width'], width + 1)
                    self.assertTrue(self.main.is_visible() if state != 'complete' else self.page.get_by_test_id('temporizador.sesion.completada').is_visible())
                self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)

    def test_TMP_005_keyboard_accessibility(self):
        self.page.keyboard.press('Tab')
        self.assertTrue(self.main.evaluate('(element) => element === document.activeElement'))
        self.page.keyboard.press('Enter')
        self.assertEqual(self.main.inner_text(), 'Pausar')
        self.page.keyboard.press('Space')
        self.assertEqual(self.main.inner_text(), 'Continuar')
        self.page.keyboard.press('Tab')
        self.assertTrue(self.reset.evaluate('(element) => element === document.activeElement'))
        self.page.keyboard.press('Enter')
        self.assert_ready()
        self.assertIn('Tiempo restante', self.time.get_attribute('aria-label'))
        self.assertEqual(self.page.locator('#status').get_attribute('aria-live'), 'polite')


if __name__ == '__main__':
    unittest.main()
