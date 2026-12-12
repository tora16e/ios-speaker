#!/usr/bin/env python3
"""
iOS Speaker v1.1.1
Windows system audio (WASAPI loopback) -> LAN WebSocket -> iPad Safari.

Windows:  pip install PyAudioWPatch   then   py sender.py
Demo:     py sender.py --demo         (test tone, no capture; works anywhere)

Only dependency is PyAudioWPatch on Windows. Everything else is stdlib.
The receiver page is embedded below and served by this same process.
"""
import argparse
import array
import base64
import hashlib
import json
import math
import os
import queue
import secrets
import socket
import struct
import sys
import threading
import time
import urllib.parse

from ui import BOARDUI_CSS, PANEL_HTML

VERSION = "1.1.1"
FRAME_MS = 10            # audio frame duration
MAX_QUEUE_FRAMES = 12    # drop oldest beyond ~120 ms of capture backlog

RECEIVER_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="iOS Speaker">
<meta name="theme-color" content="#ffffff">
<title>iOS Speaker</title>
<style>__BOARDUI_CSS__
  body { min-height:100dvh; display:flex; align-items:center; justify-content:center;
         padding:24px; }
  .wrap { width:min(520px, 100%); display:flex; flex-direction:column; gap:16px; }
  header { display:flex; align-items:center; gap:12px; padding:0 4px; }
  .logo { width:40px; height:40px; border-radius:12px; flex:none;
          background:var(--gradient-primary); display:grid; place-items:center;
          box-shadow:var(--shadow-md); }
  h1 { font-size:18px; font-weight:600; margin:0; line-height:1.4; }
  .sub { font-size:13px; color:var(--text-secondary); }
  header .pill { margin-left:auto; }
  #start { width:100%; padding:18px; font-size:18px; border-radius:16px; }
  #start:disabled { background:var(--bg-tertiary); color:var(--text-tertiary);
                    box-shadow:none; cursor:default; }
  .row { display:flex; align-items:center; gap:14px; padding:10px 0; }
  .row label { width:92px; font-size:14px; font-weight:500; color:var(--text-secondary); }
  .row input[type=range] { flex:1; }
  .row output { width:72px; text-align:right; font-size:14px; font-weight:600;
                font-variant-numeric:tabular-nums; }
  .row .meter { flex:1; }
  #stats { font-size:13px; color:var(--text-secondary); line-height:1.8;
           font-variant-numeric:tabular-nums; }
  .foot { display:flex; justify-content:center; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="logo"><svg width="22" height="22" viewBox="0 0 24 24" fill="none">
      <path d="M4 9v6h4l5 4V5L8 9H4Z" fill="#fff"/>
      <path d="M16 9c1.2 1.6 1.2 4.4 0 6M18.5 6.5c2.4 3.2 2.4 7.8 0 11"
            stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg></div>
    <div><h1>iOS Speaker</h1><div class="sub">Windowsの音をこのiPadで</div></div>
    <span class="pill" id="pill"><span class="dot"></span><span id="status">未接続</span></span>
  </header>
  <button id="start" class="btn-primary">再生開始</button>
  <section class="card" style="padding-top:10px;padding-bottom:10px">
    <div class="row"><label>受信レベル</label>
      <div class="meter"><div id="meter"></div></div>
      <output id="peakOut">-inf dB</output></div>
    <div class="row"><label>バッファ</label>
      <input id="buffer" type="range" min="30" max="300" step="10" value="80">
      <output id="bufferOut">80 ms</output></div>
    <div class="row"><label>音量</label>
      <input id="volume" type="range" min="0" max="100" value="90">
      <output id="volumeOut">90%</output></div>
  </section>
  <section class="card"><div id="stats">—</div></section>
  <div class="foot"><button id="beep" class="btn-secondary">テスト音（iPad単体）</button></div>
</div>
<script>
// iOS routes Web Audio to the ringer channel by default, so silent mode
// mutes it. 'playback' moves it to the media channel (Safari 16.4+).
// Must be set synchronously inside a user gesture.
function setPlaybackSession() {
  try {
    if (navigator.audioSession) navigator.audioSession.type = 'playback';
  } catch (e) {}
}
document.addEventListener('click', setPlaybackSession, { capture: true });
window.onerror = (msg) => {
  document.getElementById('status').textContent = 'エラー: ' + msg;
};
const token = new URLSearchParams(location.search).get('t') || '';
const $ = id => document.getElementById(id);
let ctx = null, gain = null, ws = null;
let streamRate = 48000, channels = 2;
let nextTime = 0, started = false;
let underruns = 0, dropped = 0, frames = 0, rtt = null, lastSeq = -1, lost = 0;
let peak = 0;
let serverEnded = false, pingTimer = null;

function targetBuffer() { return $('buffer').value / 1000; }
try {
  const saved = JSON.parse(localStorage.getItem('ios-speaker') || '{}');
  if (saved.buffer) $('buffer').value = saved.buffer;
  if (saved.volume) $('volume').value = saved.volume;
} catch (e) {}
function savePrefs() {
  try {
    localStorage.setItem('ios-speaker', JSON.stringify(
      { buffer: $('buffer').value, volume: $('volume').value }));
  } catch (e) {}
}
$('bufferOut').textContent = $('buffer').value + ' ms';
$('volumeOut').textContent = $('volume').value + '%';
$('buffer').oninput = e => { $('bufferOut').textContent = e.target.value + ' ms'; savePrefs(); };
$('volume').oninput = e => {
  $('volumeOut').textContent = e.target.value + '%';
  if (gain) gain.gain.value = e.target.value / 100;
  savePrefs();
};

async function wakeLock() {
  try { await navigator.wakeLock.request('screen'); } catch (e) {}
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && started) wakeLock();
});

function resample(interleaved, inRate, outRate, ch) {
  if (inRate === outRate) return interleaved;
  const inFrames = interleaved.length / ch;
  const outFrames = Math.round(inFrames * outRate / inRate);
  const out = new Float32Array(outFrames * ch);
  for (let i = 0; i < outFrames; i++) {
    const pos = i * inRate / outRate;
    const i0 = Math.floor(pos), i1 = Math.min(i0 + 1, inFrames - 1), f = pos - i0;
    for (let c = 0; c < ch; c++)
      out[i * ch + c] = interleaved[i0 * ch + c] * (1 - f) + interleaved[i1 * ch + c] * f;
  }
  return out;
}

function onAudio(buf) {
  const view = new DataView(buf);
  const seq = view.getUint32(0);
  if (lastSeq >= 0 && seq > lastSeq + 1) lost += seq - lastSeq - 1;
  lastSeq = seq;
  frames++;
  const pcm = new Int16Array(buf, 12);
  let floats = new Float32Array(pcm.length);
  for (let i = 0; i < pcm.length; i++) {
    floats[i] = pcm[i] / 32768;
    const a = Math.abs(floats[i]);
    if (a > peak) peak = a;
  }
  floats = resample(floats, streamRate, ctx.sampleRate, channels);
  const nFrames = floats.length / channels;
  const audioBuf = ctx.createBuffer(channels, nFrames, ctx.sampleRate);
  for (let c = 0; c < channels; c++) {
    const data = audioBuf.getChannelData(c);
    for (let i = 0; i < nFrames; i++) data[i] = floats[i * channels + c];
  }
  const now = ctx.currentTime;
  const queued = nextTime - now;
  if (nextTime < now + 0.005) {           // underrun: re-prime
    if (frames > 5) underruns++;
    nextTime = now + targetBuffer();
  } else if (queued > targetBuffer() + 0.15) {  // way ahead: drop this frame
    dropped++;
    return;
  }
  const src = ctx.createBufferSource();
  src.buffer = audioBuf;
  // gentle drift correction toward the target buffer
  const err = queued - targetBuffer();
  src.playbackRate.value = Math.min(1.03, Math.max(0.97, 1 + err * 0.15));
  src.connect(gain);
  src.start(nextTime);
  nextTime += audioBuf.duration / src.playbackRate.value;
}

function connect() {
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(`${proto}//${location.host}/ws?t=${encodeURIComponent(token)}`);
  ws.binaryType = 'arraybuffer';
  ws.onopen = () => { $('status').textContent = '再生中'; $('pill').className = 'pill on'; };
  ws.onmessage = ev => {
    if (typeof ev.data === 'string') {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'hello') { streamRate = msg.sampleRate; channels = msg.channels; }
      if (msg.type === 'pong') rtt = Math.round(performance.now() - msg.t);
      if (msg.type === 'bye') {
        // PC app stopped/quit: disconnect cleanly instead of reconnect-looping.
        serverEnded = true;
        started = false;
        $('status').textContent = '切断（PC側が終了）';
        $('pill').className = 'pill';
        $('start').disabled = false;
        $('start').textContent = '再生開始';
        $('meter').style.width = '0%';
        if (ctx) ctx.suspend();
        ws.close();
      }
    } else if (started) onAudio(ev.data);
  };
  ws.onclose = () => {
    if (pingTimer) { clearInterval(pingTimer); pingTimer = null; }
    if (serverEnded) return;
    $('status').textContent = '再接続中…'; $('pill').className = 'pill';
    setTimeout(connect, 1000);
  };
  pingTimer = setInterval(() => {
    if (ws && ws.readyState === 1)
      ws.send(JSON.stringify({ type: 'ping', t: performance.now() }));
  }, 2000);
}

setInterval(() => {
  if (!started) return;
  const queuedMs = Math.max(0, Math.round((nextTime - ctx.currentTime) * 1000));
  const db = peak > 0 ? Math.round(20 * Math.log10(peak)) : -Infinity;
  $('meter').style.width = Math.min(100, peak * 100) + '%';
  $('peakOut').textContent = (db === -Infinity ? '-inf' : db) + ' dB';
  peak *= 0.5;
  $('stats').innerHTML =
    `受信 ${frames} フレーム / ${streamRate} Hz → ${ctx.sampleRate} Hz (${ctx.state})<br>` +
    `バッファ実測 ${queuedMs} ms / 往復 ${rtt === null ? '—' : rtt + ' ms'}<br>` +
    `音切れ ${underruns} 回 / 破棄 ${dropped} / 欠落 ${lost} フレーム`;
}, 500);

$('beep').onclick = async () => {
  setPlaybackSession();
  const c = ctx || new (window.AudioContext || window.webkitAudioContext)();
  await c.resume();
  const osc = c.createOscillator(), g = c.createGain();
  osc.frequency.value = 880;
  g.gain.setValueAtTime(0.2, c.currentTime);
  g.gain.exponentialRampToValueAtTime(0.001, c.currentTime + 0.6);
  osc.connect(g).connect(c.destination);
  osc.start(); osc.stop(c.currentTime + 0.6);
};

$('start').onclick = async () => {
  setPlaybackSession();
  serverEnded = false;
  if (ctx) { try { await ctx.close(); } catch (e) {} }
  ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' });
  gain = ctx.createGain();
  gain.gain.value = $('volume').value / 100;
  gain.connect(ctx.destination);
  await ctx.resume();
  started = true;
  $('start').disabled = true;
  $('start').textContent = '再生中';
  wakeLock();
  connect();
};
</script>
</body>
</html>
"""
RECEIVER_HTML = RECEIVER_HTML.replace("__BOARDUI_CSS__", BOARDUI_CSS)


# ---------------------------------------------------------------- WebSocket --
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def ws_accept_key(key: str) -> str:
    digest = hashlib.sha1((key + WS_GUID).encode()).digest()
    return base64.b64encode(digest).decode()


def ws_frame(payload: bytes, opcode: int = 0x2) -> bytes:
    header = bytearray([0x80 | opcode])
    n = len(payload)
    if n < 126:
        header.append(n)
    elif n < 65536:
        header.append(126)
        header += struct.pack(">H", n)
    else:
        header.append(127)
        header += struct.pack(">Q", n)
    return bytes(header) + payload


def ws_read_frame(conn: socket.socket):
    """Return (opcode, payload) or (None, None) on close/error."""
    def recvn(n):
        data = b""
        while len(data) < n:
            chunk = conn.recv(n - len(data))
            if not chunk:
                raise ConnectionError
            data += chunk
        return data
    try:
        b0, b1 = recvn(2)
        opcode = b0 & 0x0F
        masked = b1 & 0x80
        length = b1 & 0x7F
        if length == 126:
            length = struct.unpack(">H", recvn(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", recvn(8))[0]
        mask = recvn(4) if masked else b"\0\0\0\0"
        payload = bytearray(recvn(length)) if length else bytearray()
        if masked:
            for i in range(len(payload)):
                payload[i] ^= mask[i % 4]
        return opcode, bytes(payload)
    except (ConnectionError, OSError):
        return None, None


class Client:
    def __init__(self, conn):
        self.conn = conn
        self.lock = threading.Lock()
        self.alive = True

    def send(self, data: bytes):
        with self.lock:
            try:
                self.conn.sendall(data)
            except OSError:
                self.alive = False


class Server:
    """HTTP + WebSocket server.

    Routes (all token-gated): / receiver page, /ws audio, /panel control
    panel, /api/status, /api/control (POST), /qr.svg.
    `hello` and `token` may be callables so the controller can change them
    without restarting the server.
    """

    def __init__(self, port, token, hello):
        self.port = port
        self.token = token
        self.hello = hello
        self.clients = []
        self.lock = threading.Lock()
        self.srv = None
        self.api_status = None    # () -> dict
        self.api_control = None   # (dict) -> dict
        self.qr_svg = None        # () -> bytes

    def _token(self):
        return self.token() if callable(self.token) else self.token

    def _hello(self):
        return self.hello() if callable(self.hello) else self.hello

    def broadcast(self, payload: bytes):
        frame = ws_frame(payload)
        with self.lock:
            self.clients = [c for c in self.clients if c.alive]
            clients = list(self.clients)
        for c in clients:
            c.send(frame)

    def disconnect_clients(self):
        """Tell receivers the sender is ending, then close their sockets.

        Without this the receiver page sits in its auto-reconnect loop
        forever after the PC app stops or quits.
        """
        with self.lock:
            clients = list(self.clients)
            self.clients = []
        bye = ws_frame(json.dumps({"type": "bye"}).encode(), opcode=0x1)
        close = ws_frame(b"", opcode=0x8)
        for c in clients:
            c.send(bye)
            c.send(close)
            c.alive = False
            try:
                c.conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                c.conn.close()
            except OSError:
                pass
        if clients:
            print(f"Disconnected {len(clients)} receiver(s)")

    def bind(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform != "win32":
            # On Windows SO_REUSEADDR would let a second instance steal the
            # port; elsewhere it only skips TIME_WAIT.
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.port))
        srv.listen(8)
        srv.settimeout(0.5)
        self.srv = srv

    def serve_forever(self):
        if self.srv is None:
            self.bind()
        while self.srv is not None:
            try:
                conn, _ = self.srv.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self.handle, args=(conn,), daemon=True).start()

    def close(self):
        if self.srv:
            srv, self.srv = self.srv, None
            try:
                srv.close()
            except OSError:
                pass
        with self.lock:
            clients = list(self.clients)
            self.clients = []
        for c in clients:
            c.alive = False
            try:
                c.conn.close()
            except OSError:
                pass

    def handle(self, conn):
        try:
            request = b""
            while b"\r\n\r\n" not in request and len(request) < 16384:
                chunk = conn.recv(4096)
                if not chunk:
                    conn.close()
                    return
                request += chunk
            head, _, rest = request.partition(b"\r\n\r\n")
            lines = head.decode("latin-1").split("\r\n")
            parts = lines[0].split(" ")
            method = parts[0] if parts else "GET"
            path = parts[1] if len(parts) > 1 else "/"
            parsed = urllib.parse.urlparse(path)
            params = urllib.parse.parse_qs(parsed.query)
            if params.get("t", [""])[0] != self._token():
                conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                conn.close()
                return
            headers = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            body_bytes = rest
            length = int(headers.get("content-length", 0) or 0)
            while len(body_bytes) < length:
                chunk = conn.recv(min(4096, length - len(body_bytes)))
                if not chunk:
                    break
                body_bytes += chunk
            if parsed.path == "/ws" and "websocket" in headers.get("upgrade", "").lower():
                accept = ws_accept_key(headers["sec-websocket-key"])
                conn.sendall((
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
                ).encode())
                client = Client(conn)
                with self.lock:
                    self.clients.append(client)
                client.send(ws_frame(json.dumps(self._hello()).encode(), opcode=0x1))
                print(f"[+] receiver connected ({len(self.clients)} total)")
                self.client_loop(client)
            else:
                self.http_route(conn, method, parsed.path, body_bytes)
                conn.close()
        except OSError:
            try:
                conn.close()
            except OSError:
                pass

    def http_route(self, conn, method, path, body_bytes):
        def send(body, content_type="text/html; charset=utf-8", code=200):
            if isinstance(body, str):
                body = body.encode()
            conn.sendall(
                f"HTTP/1.1 {code} OK\r\nContent-Type: {content_type}\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Cache-Control: no-store\r\n\r\n".encode() + body)

        if path == "/panel":
            send(PANEL_HTML)
        elif path == "/api/status" and self.api_status:
            send(json.dumps(self.api_status()), "application/json")
        elif path == "/api/control" and method == "POST" and self.api_control:
            try:
                payload = json.loads(body_bytes.decode() or "{}")
            except ValueError:
                payload = {}
            send(json.dumps(self.api_control(payload)), "application/json")
        elif path == "/qr.svg" and self.qr_svg:
            send(self.qr_svg(), "image/svg+xml")
        elif path == "/":
            send(RECEIVER_HTML)
        else:
            send(b"not found", "text/plain", code=404)

    def client_loop(self, client):
        while client.alive:
            opcode, payload = ws_read_frame(client.conn)
            if opcode is None or opcode == 0x8:
                break
            if opcode == 0x9:      # ping -> pong
                client.send(ws_frame(payload, opcode=0xA))
            elif opcode == 0x1:    # text: app-level ping for RTT
                try:
                    msg = json.loads(payload.decode())
                    if msg.get("type") == "ping":
                        client.send(ws_frame(json.dumps(
                            {"type": "pong", "t": msg.get("t")}).encode(), opcode=0x1))
                except (ValueError, UnicodeDecodeError):
                    pass
        client.alive = False
        try:
            client.conn.close()
        except OSError:
            pass
        print("[-] receiver disconnected")


# ------------------------------------------------- Windows volume comp. --
# The loopback tap sits after the endpoint volume on some machines, so the
# captured signal shrinks with the Windows volume slider. Read the master
# volume (dB) via IAudioEndpointVolume and apply the inverse gain.
MAX_COMP_DB = 24.0


def compensation_gain(volume_db: float) -> float:
    if volume_db >= 0:
        return 1.0
    return 10 ** (min(-volume_db, MAX_COMP_DB) / 20)


def apply_gain(data: bytes, gain: float) -> bytes:
    if gain == 1.0:
        return data
    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    ceiling = 32112  # -0.17 dBFS headroom
    for i, s in enumerate(samples):
        v = int(s * gain)
        samples[i] = ceiling if v > ceiling else -ceiling if v < -ceiling else v
    return samples.tobytes()


class VolumeMonitor:
    """Polls the default render endpoint's master volume via raw COM."""

    def __init__(self, on_device_change=None):
        self.volume_db = 0.0
        self.muted = False
        self.ok = False
        self._warned_mute = False
        self.device_id = None
        self.on_device_change = on_device_change

    @property
    def gain(self):
        return compensation_gain(self.volume_db) if self.ok else 1.0

    def run(self, stop):
        import ctypes
        import uuid
        from ctypes import wintypes

        ole32 = ctypes.windll.ole32
        ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

        def guid(text):
            u = uuid.UUID(text)
            return GUID(u.time_low, u.time_mid, u.time_hi_version,
                        (ctypes.c_ubyte * 8)(*u.bytes[8:]))

        CLSID_ENUM = guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
        IID_ENUM = guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        IID_VOL = guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")

        def vcall(ptr, index, restype, argtypes, *args):
            vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents
            fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(
                ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[index])
            return fn(ptr, *args)

        def release(ptr):
            if ptr:
                vcall(ptr, 2, wintypes.ULONG, [])

        while not stop.is_set():
            enum = device = volume = None
            try:
                enum = ctypes.c_void_p()
                hr = ole32.CoCreateInstance(
                    ctypes.byref(CLSID_ENUM), None, 1,  # CLSCTX_INPROC_SERVER
                    ctypes.byref(IID_ENUM), ctypes.byref(enum))
                if hr != 0:
                    raise OSError(f"CoCreateInstance hr={hr:#x}")
                device = ctypes.c_void_p()
                # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender, eMultimedia)
                hr = vcall(enum, 4, ctypes.c_long,
                           [wintypes.DWORD, wintypes.DWORD,
                            ctypes.POINTER(ctypes.c_void_p)],
                           0, 1, ctypes.byref(device))
                if hr != 0:
                    raise OSError(f"GetDefaultAudioEndpoint hr={hr:#x}")
                volume = ctypes.c_void_p()
                # IMMDevice::Activate(IID_IAudioEndpointVolume, CLSCTX_ALL)
                hr = vcall(device, 3, ctypes.c_long,
                           [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p,
                            ctypes.POINTER(ctypes.c_void_p)],
                           ctypes.byref(IID_VOL), 0x17, None, ctypes.byref(volume))
                if hr != 0:
                    raise OSError(f"Activate hr={hr:#x}")
                level = ctypes.c_float()
                hr = vcall(volume, 8, ctypes.c_long,  # GetMasterVolumeLevel
                           [ctypes.POINTER(ctypes.c_float)], ctypes.byref(level))
                if hr != 0:
                    raise OSError(f"GetMasterVolumeLevel hr={hr:#x}")
                mute = wintypes.BOOL()
                vcall(volume, 15, ctypes.c_long,  # GetMute
                      [ctypes.POINTER(wintypes.BOOL)], ctypes.byref(mute))
                # IMMDevice::GetId — detect default-device switches
                id_ptr = ctypes.c_wchar_p()
                if vcall(device, 4, ctypes.c_long,
                         [ctypes.POINTER(ctypes.c_wchar_p)],
                         ctypes.byref(id_ptr)) == 0 and id_ptr.value:
                    if self.device_id is not None and id_ptr.value != self.device_id:
                        print("Default output device changed; restarting capture")
                        if self.on_device_change:
                            self.on_device_change()
                    self.device_id = id_ptr.value
                    ole32.CoTaskMemFree(id_ptr)
                self.volume_db = level.value
                self.muted = bool(mute.value)
                if not self.ok:
                    print(f"Volume compensation on (Windows {level.value:.1f} dB)")
                self.ok = True
                if self.muted and not self._warned_mute:
                    print("  ! Windows is muted: loopback signal is silence, "
                          "compensation cannot recover it")
                    self._warned_mute = True
                elif not self.muted:
                    self._warned_mute = False
            except Exception as e:
                if self.ok or not hasattr(self, "_err_shown"):
                    print(f"(volume compensation unavailable: {e})")
                    self._err_shown = True
                self.ok = False
            finally:
                release(volume)
                release(device)
                release(enum)
            stop.wait(0.25)


# ------------------------------------------------------------------ capture --
def demo_frames(rate, channels, out_queue, stop):
    """Stereo test tone: L 440 Hz / R 660 Hz alternating each second."""
    per_frame = rate * FRAME_MS // 1000
    phase = [0.0, 0.0]
    t0 = time.monotonic()
    frame_no = 0
    while not stop.is_set():
        freqs = (440, 660) if int(time.monotonic() - t0) % 2 == 0 else (660, 440)
        samples = array.array("h")
        for _ in range(per_frame):
            for c in range(channels):
                f = freqs[c % 2]
                phase[c] += 2 * math.pi * f / rate
                samples.append(int(0.18 * 32767 * math.sin(phase[c])))
        put_frame(out_queue, samples.tobytes())
        frame_no += 1
        delay = t0 + frame_no * FRAME_MS / 1000 - time.monotonic()
        if delay > 0:
            time.sleep(delay)


def put_frame(out_queue, data):
    while out_queue.qsize() >= MAX_QUEUE_FRAMES:
        try:
            out_queue.get_nowait()
        except queue.Empty:
            break
    out_queue.put(data)


def windows_capture(device_index, out_queue, stop, info, ready=None,
                    restart=None):
    """Capture loop with automatic recovery.

    Reinitializes when the stream fails or when `restart` is set (default
    output device changed). `info` is updated with rate/channels/device on
    every (re)start; if the format changes after clients connected, the
    hello message of new connections reflects it.
    """
    import pyaudiowpatch as pyaudio

    while not stop.is_set():
        p = None
        stream = None
        keepalive = None
        try:
            p = pyaudio.PyAudio()
            if device_index is not None:
                device = p.get_device_info_by_index(device_index)
            else:
                try:
                    device = p.get_default_wasapi_loopback()
                except Exception:
                    wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                    speakers = p.get_device_info_by_index(
                        wasapi["defaultOutputDevice"])
                    device = None
                    for loopback in p.get_loopback_device_info_generator():
                        if speakers["name"] in loopback["name"]:
                            device = loopback
                            break
                    if device is None:
                        raise RuntimeError(
                            "Default loopback device not found. "
                            "Run: py -m pyaudiowpatch")
            rate = int(device["defaultSampleRate"])
            channels = max(1, min(2, int(device["maxInputChannels"])))
            info.update(sampleRate=rate, channels=channels,
                        device=device["name"])
            if ready is not None:
                ready.set()
            print(f"Capturing: {device['name']}  {rate} Hz  {channels}ch")

            # Silent render stream keeps the WASAPI engine (and loopback
            # callbacks) alive while nothing else is playing.
            try:
                wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                keepalive = p.open(
                    format=pyaudio.paInt16, channels=channels, rate=rate,
                    output=True,
                    output_device_index=wasapi["defaultOutputDevice"],
                    frames_per_buffer=rate // 10)
                silence = b"\x00" * (rate // 10) * channels * 2

                def feed_silence(ka=keepalive, data=silence):
                    while not stop.is_set() and not (
                            restart is not None and restart.is_set()):
                        try:
                            ka.write(data)
                        except Exception:
                            return
                threading.Thread(target=feed_silence, daemon=True).start()
            except Exception as e:
                print(f"(keepalive stream unavailable: {e})")
                keepalive = None

            per_frame = rate * FRAME_MS // 1000
            stream = p.open(format=pyaudio.paInt16, channels=channels,
                            rate=rate, input=True,
                            input_device_index=device["index"],
                            frames_per_buffer=per_frame)
            while not stop.is_set() and not (
                    restart is not None and restart.is_set()):
                data = stream.read(per_frame, exception_on_overflow=False)
                put_frame(out_queue, data)
            if restart is not None:
                restart.clear()
        except Exception as e:
            if stop.is_set():
                break
            print(f"Capture error: {e} — retrying in 1s")
            if ready is not None and not ready.is_set():
                # First start failed: surface it instead of looping forever
                # only if it is a missing-device error the user must fix.
                if isinstance(e, RuntimeError):
                    info.update(error=str(e))
                    ready.set()
                    return
            stop.wait(1.0)
        finally:
            for s in (stream, keepalive):
                if s is not None:
                    try:
                        s.stop_stream()
                        s.close()
                    except Exception:
                        pass
            if p is not None:
                try:
                    p.terminate()
                except Exception:
                    pass


def list_devices():
    import pyaudiowpatch as pyaudio
    p = pyaudio.PyAudio()
    for d in p.get_loopback_device_info_generator():
        print(f"[{d['index']}] {d['name']}  {int(d['defaultSampleRate'])} Hz  "
              f"{d['maxInputChannels']}ch")
    p.terminate()


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())
    finally:
        s.close()


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DEFAULT_CONFIG = {
    "port": 8765,
    "token": None,
    "device_index": None,      # None = follow Windows default output
    "compensation": True,
    "autostart": False,
}


def load_config():
    path = os.path.join(app_dir(), "config.json")
    config = dict(DEFAULT_CONFIG)
    # migrate the prototype's token.txt
    token_path = os.path.join(app_dir(), "token.txt")
    if os.path.exists(token_path):
        config["token"] = open(token_path).read().strip() or None
    if os.path.exists(path):
        try:
            config.update(json.load(open(path)))
        except (ValueError, OSError):
            pass
    if not config.get("token"):
        config["token"] = secrets.token_urlsafe(9)
        save_config(config)
    return config


def save_config(config):
    path = os.path.join(app_dir(), "config.json")
    try:
        with open(path, "w") as f:
            json.dump(config, f, indent=2)
    except OSError:
        pass


class Engine:
    """Capture -> compensation -> WebSocket broadcast. GUI and CLI share it."""

    def __init__(self, config, demo=False, server=None):
        self.config = config
        self.demo = demo
        self.external_server = server
        self.stop_event = threading.Event()
        self.restart_event = threading.Event()
        self.queue = queue.Queue()
        self.info = {"sampleRate": 48000, "channels": 2, "device": "—"}
        self.server = None
        self.monitor = None
        self.threads = []
        self.running = False
        self.status = {"level_db": float("-inf"), "receivers": 0,
                       "win_db": None, "comp_db": 0.0, "muted": False,
                       "device": "—"}

    @property
    def url(self):
        return (f"http://{lan_ip()}:{self.config['port']}"
                f"/?t={self.config['token']}")

    def start(self):
        if self.running:
            return
        self.stop_event.clear()
        self.restart_event.clear()
        if self.demo:
            capture = threading.Thread(
                target=demo_frames, args=(48000, 2, self.queue, self.stop_event),
                daemon=True)
            capture.start()
            self.threads.append(capture)
            self.info.update(device="Demo tone")
        else:
            if sys.platform != "win32":
                raise RuntimeError("Capture needs Windows. Use --demo elsewhere.")
            ready = threading.Event()
            capture = threading.Thread(
                target=windows_capture,
                args=(self.config.get("device_index"), self.queue,
                      self.stop_event, self.info, ready, self.restart_event),
                daemon=True)
            capture.start()
            self.threads.append(capture)
            if not ready.wait(timeout=10):
                self.stop()
                raise RuntimeError("Audio capture did not start.")
            if self.info.get("error"):
                err = self.info.pop("error")
                self.stop()
                raise RuntimeError(err)

        if self.external_server is not None:
            self.server = self.external_server
        else:
            hello = {"type": "hello", "sampleRate": self.info["sampleRate"],
                     "channels": self.info["channels"], "frameMs": FRAME_MS}
            self.server = Server(self.config["port"],
                                 self.config["token"], hello)
            # Bind synchronously so port conflicts surface immediately.
            try:
                self.server.bind()
            except OSError as e:
                self.stop()
                raise RuntimeError(
                    f"Port {self.config['port']} is in use "
                    f"(already running?): {e}")
            t = threading.Thread(target=self.server.serve_forever, daemon=True)
            t.start()
            self.threads.append(t)

        if (sys.platform == "win32" and not self.demo
                and self.config.get("compensation", True)):
            follow_default = self.config.get("device_index") is None
            self.monitor = VolumeMonitor(
                on_device_change=(self.restart_event.set
                                  if follow_default else None))
            t = threading.Thread(target=self.monitor.run,
                                 args=(self.stop_event,), daemon=True)
            t.start()
            self.threads.append(t)

        t = threading.Thread(target=self._pacer, daemon=True)
        t.start()
        self.threads.append(t)
        self.running = True
        print(f"Serving {self.url}")

    def stop(self):
        self.stop_event.set()
        if self.server is not None:
            self.server.disconnect_clients()
            if self.external_server is None:
                self.server.close()
        self.server = None
        self.running = False

    def _pacer(self):
        rate, channels = self.info["sampleRate"], self.info["channels"]
        silence = bytes(rate * FRAME_MS // 1000 * channels * 2)
        seq = 0
        peak = 0
        gain = 1.0
        next_tick = time.monotonic()
        while not self.stop_event.is_set():
            try:
                data = self.queue.get(timeout=FRAME_MS / 1000)
            except queue.Empty:
                data = silence
            if self.monitor is not None:
                target = self.monitor.gain
                gain += (target - gain) * 0.2  # smooth, avoid clicks
                if abs(gain - target) < 0.001:
                    gain = target
                data = apply_gain(data, gain)
            header = struct.pack(">Id", seq, time.monotonic() * 1000)
            if self.server is not None:
                self.server.broadcast(header + data)
            samples = array.array("h")
            samples.frombytes(data[: len(data) // 2 * 2])
            if samples:
                peak = max(peak, max(abs(s) for s in samples))
            seq += 1
            if seq % 100 == 0:
                db = 20 * math.log10(peak / 32768) if peak else float("-inf")
                self.status.update(
                    level_db=db,
                    receivers=len(self.server.clients) if self.server else 0,
                    win_db=(self.monitor.volume_db
                            if self.monitor and self.monitor.ok else None),
                    comp_db=20 * math.log10(gain) if gain > 0 else 0.0,
                    muted=bool(self.monitor and self.monitor.muted),
                    device=self.info.get("device", "—"))
                comp = ""
                if self.status["win_db"] is not None:
                    comp = (f"  win {self.status['win_db']:.1f} dB"
                            f"  comp +{self.status['comp_db']:.1f} dB"
                            + ("  MUTED" if self.status["muted"] else ""))
                print(f"  level {db:6.1f} dBFS  "
                      f"receivers={self.status['receivers']}{comp}")
                peak = 0
            next_tick += FRAME_MS / 1000
            delay = next_tick - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            elif delay < -0.1:
                next_tick = time.monotonic()


def main():
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Windows audio -> iPad speaker")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--demo", action="store_true",
                    help="test tone instead of capture")
    ap.add_argument("--device-index", type=int, default=None,
                    help="loopback device index (see --list-devices)")
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("--token", default=None, help="fixed access token")
    ap.add_argument("--new-token", action="store_true",
                    help="regenerate the saved token")
    ap.add_argument("--no-compensation", action="store_true",
                    help="do not cancel out the Windows volume slider")
    args = ap.parse_args()

    if args.list_devices:
        list_devices()
        return

    config = load_config()
    if args.port:
        config["port"] = args.port
    if args.device_index is not None:
        config["device_index"] = args.device_index
    if args.token:
        config["token"] = args.token
    if args.new_token:
        config["token"] = secrets.token_urlsafe(9)
    if args.no_compensation:
        config["compensation"] = False
    save_config(config)

    engine = Engine(config, demo=args.demo)
    try:
        engine.start()
    except RuntimeError as e:
        raise SystemExit(str(e))

    print("\n  iPadのカメラでQRを読むか、SafariでURLを開く:\n")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(engine.url)
        qr.print_ascii(invert=True)
    except ImportError:
        print("  (QR表示には: py -m pip install qrcode)")
    print(f"\n    {engine.url}\n")
    print("  同じWi-Fiに接続して、「再生開始」をタップ。Ctrl+Cで終了。")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        engine.stop()
        print("\nbye")


if __name__ == "__main__":
    main()
