"""Core tests that run anywhere (no Windows / audio hardware needed).

Run:  py -m unittest discover tests
"""
import array
import math
import os
import sys
import time
import unittest
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sender


class GainTest(unittest.TestCase):
    def test_inverse_of_slider(self):
        self.assertAlmostEqual(
            20 * math.log10(sender.compensation_gain(-12)), 12, places=5)

    def test_cap(self):
        self.assertAlmostEqual(
            20 * math.log10(sender.compensation_gain(-60)),
            sender.MAX_COMP_DB, places=5)

    def test_no_boost_at_full_volume(self):
        self.assertEqual(sender.compensation_gain(0), 1.0)
        self.assertEqual(sender.compensation_gain(3), 1.0)

    def test_apply_gain_restores_and_clips(self):
        data = array.array("h", [1000, -1000, 30000, -30000]).tobytes()
        out = array.array("h")
        out.frombytes(sender.apply_gain(data, sender.compensation_gain(-12)))
        self.assertAlmostEqual(out[0], 3981, delta=1)
        self.assertEqual(out[2], 32112)
        self.assertEqual(out[3], -32112)
        self.assertEqual(sender.apply_gain(data, 1.0), data)


class WebSocketFrameTest(unittest.TestCase):
    def test_binary_frame_header(self):
        frame = sender.ws_frame(b"\x01\x02\x03")
        self.assertEqual(frame[0], 0x82)          # FIN + binary
        self.assertEqual(frame[1], 3)             # payload length
        self.assertEqual(frame[2:], b"\x01\x02\x03")

    def test_extended_length(self):
        frame = sender.ws_frame(bytes(300))
        self.assertEqual(frame[1], 126)
        self.assertEqual(int.from_bytes(frame[2:4], "big"), 300)


class EngineDemoTest(unittest.TestCase):
    def test_demo_serves_page_and_stops(self):
        cfg = dict(sender.DEFAULT_CONFIG, port=18767, token="test123")
        engine = sender.Engine(cfg, demo=True)
        engine.start()
        try:
            time.sleep(1.2)
            self.assertTrue(engine.running)
            self.assertAlmostEqual(engine.status["level_db"], -14.9, delta=1.0)
            page = urllib.request.urlopen(
                "http://127.0.0.1:18767/?t=test123").read()
            self.assertIn(b"iOS Speaker", page)
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen("http://127.0.0.1:18767/")
            self.assertEqual(cm.exception.code, 403)
            # second instance on same port must fail cleanly
            with self.assertRaises(RuntimeError):
                sender.Engine(cfg, demo=True).start()
        finally:
            engine.stop()
        self.assertFalse(engine.running)


if __name__ == "__main__":
    unittest.main()


class PanelApiTest(unittest.TestCase):
    def test_panel_status_control(self):
        import json as _json
        import threading as _t
        from app import Controller
        cfg = dict(sender.DEFAULT_CONFIG, port=18770, token="test123")
        c = Controller(cfg, demo=True)
        c.server.bind()
        _t.Thread(target=c.server.serve_forever, daemon=True).start()
        c.start_engine()
        try:
            def get(path):
                return urllib.request.urlopen(
                    f"http://127.0.0.1:18770{path}?t=test123").read()
            self.assertIn(b"qr-card", get("/panel"))
            st = _json.loads(get("/api/status"))
            self.assertTrue(st["running"])
            req = urllib.request.Request(
                "http://127.0.0.1:18770/api/control?t=test123",
                data=_json.dumps({"action": "stop"}).encode(),
                headers={"Content-Type": "application/json"})
            self.assertFalse(_json.loads(
                urllib.request.urlopen(req).read())["running"])
            # panel stays reachable while engine stopped
            self.assertIn(b"qr-card", get("/panel"))
        finally:
            c.stop_engine()
            c.server.close()


class DisconnectTest(unittest.TestCase):
    def test_stop_sends_bye_and_closes(self):
        import socket as _socket
        server = sender.Server(0, "t", {})
        a, b = _socket.socketpair()
        client = sender.Client(a)
        server.clients.append(client)
        server.disconnect_clients()
        data = b.recv(4096)
        self.assertIn(b'"bye"', data)
        self.assertEqual(server.clients, [])
        self.assertFalse(client.alive)
        b.close()
