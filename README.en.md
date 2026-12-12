# iOS Speaker

**Turn an iPhone or iPad into a wireless speaker for Windows.**

Windows system audio is captured with WASAPI loopback and streamed over
your LAN to a receiver page in iOS Safari. No app to install on the iOS
side, no account, no subscription.

```
Windows audio → WASAPI loopback → WebSocket (LAN) → iOS Safari → speakers
```

## Why not Bluetooth or AirPlay?

- **Bluetooth**: iOS devices can't act as a Bluetooth audio sink, so they
  never appear as a Windows output device.
- **AirPlay**: iPads/iPhones are senders, not receivers — and the protocol
  carries a ~2 s buffer by design (AirPlay 2 buffered streams ~0.5 s),
  which ruins video lip-sync and games.
- **This**: ~80 ms default buffer (adjustable 30–300 ms), uncompressed
  16-bit PCM, drift-corrected scheduling playback in Web Audio.

## Features

- **Control panel** in a native window (pywebview): QR code, device
  picker, level meter, receiver count, log. Light/dark follows the OS.
  Design language based on [BoardUI](https://github.com/BoardUI/boardui)
  tokens.
- **Windows volume compensation**: the master volume is read via COM
  (`IAudioEndpointVolume`) and its inverse gain applied, so turning
  Windows down doesn't turn the iPad down. (Mute can't be compensated —
  the signal itself is silent.)
- **Follows the default output device**: switch Windows output and
  capture re-attaches automatically.
- **Tray resident**, optional start-at-login, settings in `config.json`.
- **Single instance**: launching again opens the existing panel; if the
  port is taken by another app it steps to the next one.
- Receiver page keeps its buffer/volume settings and can be added to
  the iOS home screen. The URL carries a persistent token, so only
  people with the link can listen.

## Usage

1. Put Windows and the iPhone/iPad on the same Wi-Fi/LAN. Wired Ethernet
   for the PC is more stable.
2. Run `start.bat` (installs Python dependencies on first run). Allow
   the Windows Firewall prompt for private networks.
3. Scan the QR code with the iOS camera, tap **再生開始** (Start).
4. Turn off iOS silent mode — Web Audio is routed to the ringer channel
   by default, so silent mode mutes it (a `navigator.audioSession`
   workaround is included, but switching silent mode off is reliable).

Buffer slider: lower is less latency; raise it if audio drops out.
~80 ms suits video, 40–60 ms casual games. Not for competitive or
rhythm games.

## Build a single .exe

`build.bat` produces `dist\iOSSpeaker.exe` via PyInstaller.

## Command line

```
py sender.py                  console mode (QR in terminal)
py sender.py --demo           test tone instead of capture
py sender.py --list-devices   loopback devices
py sender.py --device-index N capture a specific device
py sender.py --port 9000      change port
py sender.py --new-token      regenerate the access token
py sender.py --no-compensation
```

## Limitations

- Safari must stay in the foreground; locking the screen or switching
  apps stops playback (Wake Lock is attempted).
- The PC speakers keep playing too (loopback is a copy of what's
  rendered). Lower their volume, or point Windows output at an unused
  device (e.g. monitor HDMI) — capture follows automatically.
- Audio is uncompressed PCM (~1.5 Mbps at 48 kHz stereo), LAN only.

## How it works

- Capture: PyAudioWPatch WASAPI loopback, 10 ms frames of 16-bit PCM,
  broadcast over WebSocket. A silent render stream plus silence-frame
  padding works around WASAPI stopping callbacks during silence.
- Volume compensation: raw COM via ctypes, no extra dependency.
- Receiver: Web Audio scheduled playback with a jitter buffer and
  ±3 % playback-rate drift correction. AudioWorklet needs HTTPS, which
  a LAN page doesn't have, hence scheduled buffers.

## License

MIT. Dependencies: PyAudioWPatch, qrcode, Pillow, pystray, pywebview.
