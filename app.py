#!/usr/bin/env python3
"""iOS Speaker — desktop app.

Serves a BoardUI-style control panel locally and shows it in a native
window (pywebview / Edge WebView2 on Windows). Closing the window keeps
streaming from the system tray. Launching a second copy just opens the
existing instance's panel instead of erroring on the port.
"""
import collections
import io
import json
import os
import sys
import threading
import urllib.request
import webbrowser

import sender
from sender import Engine, Server, load_config, save_config, VERSION


class LogCapture:
    def __init__(self, lines):
        self.lines = lines
        self.buf = ""
        self.orig = sys.stdout

    def write(self, text):
        self.buf += text
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip() and not line.strip().startswith("level "):
                self.lines.append(line.rstrip())
        if self.orig:
            try:
                self.orig.write(text)
            except Exception:
                pass

    def flush(self):
        pass


def list_loopback_devices():
    devices = [{"label": "既定の出力デバイス（自動追従）", "index": None}]
    try:
        import pyaudiowpatch as pyaudio
        p = pyaudio.PyAudio()
        for d in p.get_loopback_device_info_generator():
            devices.append({"label": d["name"], "index": d["index"]})
        p.terminate()
    except Exception:
        pass
    return devices


def set_autostart(enabled):
    if sys.platform != "win32":
        return
    import winreg
    if getattr(sys, "frozen", False):
        command = f'"{sys.executable}"'
    else:
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.exists(pythonw):
            pythonw = sys.executable
        command = f'"{pythonw}" "{os.path.abspath(__file__)}"'
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Run",
                         0, winreg.KEY_SET_VALUE)
    try:
        if enabled:
            winreg.SetValueEx(key, "iOSSpeaker", 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, "iOSSpeaker")
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)


class Controller:
    def __init__(self, config, demo=False):
        self.config = config
        self.demo = demo
        self.engine = None
        self.log_lines = collections.deque(maxlen=80)
        self._devices = None
        self._devices_at = 0
        self.server = Server(
            config["port"],
            token=lambda: self.config["token"],
            hello=lambda: {
                "type": "hello",
                "sampleRate": (self.engine.info["sampleRate"]
                               if self.engine else 48000),
                "channels": (self.engine.info["channels"]
                             if self.engine else 2),
                "frameMs": sender.FRAME_MS})
        self.server.api_status = self.status
        self.server.api_control = self.control
        self.server.qr_svg = self.qr_svg

    @property
    def url(self):
        return (f"http://{sender.lan_ip()}:{self.config['port']}"
                f"/?t={self.config['token']}")

    @property
    def panel_url(self):
        return (f"http://127.0.0.1:{self.config['port']}"
                f"/panel?t={self.config['token']}")

    def devices(self):
        import time
        if self._devices is None or time.time() - self._devices_at > 15:
            self._devices = list_loopback_devices()
            self._devices_at = time.time()
        return self._devices

    def status(self):
        s = self.engine.status if self.engine else {}
        level = s.get("level_db")
        return {
            "version": VERSION,
            "running": bool(self.engine and self.engine.running),
            "url": self.url,
            "receivers": s.get("receivers", 0),
            "level_db": (None if level in (None, float("-inf")) else level),
            "win_db": s.get("win_db"),
            "comp_db": s.get("comp_db", 0.0),
            "muted": s.get("muted", False),
            "device": s.get("device", "—"),
            "device_index": self.config.get("device_index"),
            "devices": self.devices(),
            "compensation": self.config.get("compensation", True),
            "autostart": self.config.get("autostart", False),
            "log": list(self.log_lines),
        }

    def qr_svg(self):
        try:
            import qrcode
            import qrcode.image.svg
            img = qrcode.make(self.url,
                              image_factory=qrcode.image.svg.SvgPathImage)
            buf = io.BytesIO()
            img.save(buf)
            return buf.getvalue()
        except Exception:
            return b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'

    def start_engine(self):
        if self.engine and self.engine.running:
            return
        self.engine = Engine(self.config, demo=self.demo, server=self.server)
        self.engine.start()

    def stop_engine(self):
        if self.engine:
            self.engine.stop()
            self.engine = None

    def control(self, payload):
        action = payload.get("action")
        try:
            if action == "start":
                self.start_engine()
            elif action == "stop":
                self.stop_engine()
            elif action == "set_device":
                self.config["device_index"] = payload.get("index")
                save_config(self.config)
                if self.engine and self.engine.running:
                    self.stop_engine()
                    self.start_engine()
            elif action == "set_compensation":
                self.config["compensation"] = bool(payload.get("value"))
                save_config(self.config)
                if self.engine and self.engine.running:
                    self.stop_engine()
                    self.start_engine()
            elif action == "set_autostart":
                self.config["autostart"] = bool(payload.get("value"))
                save_config(self.config)
                set_autostart(self.config["autostart"])
        except Exception as e:
            print(f"Error: {e}")
        return self.status()


def existing_instance(config):
    """True if another iOS Speaker already serves this port."""
    try:
        url = (f"http://127.0.0.1:{config['port']}/api/status"
               f"?t={config['token']}")
        with urllib.request.urlopen(url, timeout=1.5) as r:
            return "version" in json.loads(r.read())
    except Exception:
        return False


def open_window(url, controller=None):
    """Native window via pywebview; falls back to the default browser."""
    try:
        import webview
    except ImportError:
        webbrowser.open(url)
        return None
    window = webview.create_window(
        "iOS Speaker", url, width=600, height=860,
        min_size=(440, 600), background_color="#f7f7f7")
    if controller is not None:
        def on_closing():
            window.hide()          # keep streaming from the tray
            return False
        window.events.closing += on_closing
    return window


def start_tray(controller, window):
    try:
        import pystray
        from PIL import Image
        icon_path = os.path.join(sender.app_dir(), "icon.png")
        img = Image.open(icon_path) if os.path.exists(icon_path) else \
            Image.new("RGB", (64, 64), "#2e90fa")

        def show(icon=None, item=None):
            if window is not None:
                window.show()
            else:
                webbrowser.open(controller.panel_url)

        def quit_app(icon, item):
            controller.stop_engine()      # sends bye + disconnects receivers
            controller.server.close()
            icon.stop()
            os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("パネルを開く", show, default=True),
            pystray.MenuItem("終了", quit_app))
        tray = pystray.Icon("iOSSpeaker", img, "iOS Speaker", menu)
        threading.Thread(target=tray.run, daemon=True).start()
        return tray
    except Exception:
        return None


def main():
    demo = bool(os.environ.get("IPAD_SPEAKER_DEMO"))
    config = load_config()

    # Single instance: a second launch opens the existing panel.
    if existing_instance(config):
        url = (f"http://127.0.0.1:{config['port']}/panel"
               f"?t={config['token']}")
        window = open_window(url)
        if window is not None:
            import webview
            webview.start()
        return

    controller = Controller(config, demo=demo)
    sys.stdout = LogCapture(controller.log_lines)

    # Bind, stepping to the next port if a foreign app holds ours.
    for attempt in range(11):
        try:
            controller.server.bind()
            break
        except OSError:
            if attempt == 10:
                raise SystemExit("空きポートが見つかりませんでした")
            config["port"] += 1
            controller.server.port = config["port"]
            print(f"Port in use, trying {config['port']}")
    save_config(config)
    threading.Thread(target=controller.server.serve_forever,
                     daemon=True).start()
    try:
        controller.start_engine()
    except Exception as e:
        print(f"Error: {e}")

    window = open_window(controller.panel_url, controller)
    start_tray(controller, window)
    if window is not None:
        import webview
        webview.start()       # blocks; window hides to tray on close
    else:
        print(f"Panel: {controller.panel_url}")
        threading.Event().wait()


if __name__ == "__main__":
    main()
