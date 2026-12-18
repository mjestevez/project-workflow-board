"""Web Push integration checks with synthetic devices and local HTTP only."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import test_board_server as server_tests
from test_board_server import remote, ORIGIN


class NotificationTests(unittest.TestCase):
    cookie = ""
    request = server_tests.RemoteBoardTest.request
    serving = server_tests.RemoteBoardTest.serving
    login = server_tests.RemoteBoardTest.login
    sign_in = server_tests.RemoteBoardTest.sign_in

    def test_push_authentication_devices_and_expiry(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = remote.Catalog(Path(directory), {})
            device = {"endpoint": "https://web.push.apple.com/example", "keys": {"auth": "a"*22, "p256dh": "B"+"x"*86}}
            form = {"subscription": json.dumps(device)}
            with self.serving(catalog):
                self.assertEqual(self.request("/push/key")[0], 401)
                self.assertEqual(self.request("/push/subscribe", form=form)[0], 401)
                self.assertEqual(self.request("/notifications-sw.js")[0], 200)
                self.sign_in()
                key = json.loads(self.request("/push/key")[1])
                self.assertEqual(list(key), ["publicKey"])
                self.assertEqual(self.request("/push/subscribe", form=form, origin="https://bad.test")[0], 403)
                for url in ("http://127.0.0.1/", "https://web.push.apple.com@localhost/", "https://fcm.googleapis.com.evil/test"):
                    invalid = {"subscription": json.dumps({**device, "endpoint": url})}
                    self.assertEqual(self.request("/push/subscribe", form=invalid)[0], 400)
                self.assertTrue(json.loads(self.request("/push/subscribe", form=form)[1])["active"])
                self.assertFalse(json.loads(self.request("/push/unsubscribe", form=form)[1])["active"])
                self.request("/push/subscribe", form=form)
            with self.serving(catalog):
                self.assertEqual(key, json.loads(self.request("/push/key")[1]))
                notifier = self.server.RequestHandlerClass.notifier
                self.assertEqual(notifier.devices(), [device])
                with patch.object(remote.push, "node", return_value=[410]):
                    self.request("/push/test", form=form)
                self.assertEqual(notifier.devices(), [])
                self.request("/push/subscribe", form=form)
                self.request("/logout", form={})
                self.assertEqual(notifier.devices(), [])

    def test_push_attention_transitions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / ".git/project-workflow-board"
            folder.mkdir(parents=True)
            sessions = remote.SessionStore(root, b"credentials", time.time)
            notifier = remote.push.Notifications(sessions, ORIGIN)
            info = dict(port=12345, root=str(root), token="test")
            card = dict(id="task", status="blocked", title="Revisar", detail="Pregunta privada")
            with patch.object(remote.http.client, "HTTPConnection") as http, patch.object(notifier, "deliver") as send:
                def check(**fields):
                    card.update(fields)
                    response = http.return_value.getresponse.return_value
                    response.status = 200
                    response.read.return_value = json.dumps({"features": [card]})
                    notifier.stamps.clear()
                    notifier.check("example", info, ["one", "two"])

                check()
                check(updated=42)
                self.assertEqual(send.call_count, 1)
                self.assertNotIn("privada", str(send.call_args))
                check(transition_at=123)
                check(detail="Otra pregunta")
                check(command="private command")
                check(status="working")
                check(status="approval", stage="design")
                check(stage="implementation")
                check(status="error")
                check(status="paused", paused_by_user=True)
                check(paused_by_user=False, paused_until=234)
                check(paused_until=None)
                check(status="blocked", queue_position=1)
                check(status="ready")
                self.assertEqual(send.call_count, 8)
                self.assertNotIn("private command", str(send.call_args_list))

if __name__ == "__main__":
    unittest.main(defaultTest="NotificationTests")
