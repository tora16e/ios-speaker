"""BoardUI-style design tokens + control panel page.

Visual language follows BoardUI (https://github.com/BoardUI/boardui, MIT):
semantic tokens, neutral surfaces, blue accent gradient for primary
actions, rounded-3xl cards, Inter-like type scale. Light and dark flip
through the same token names via prefers-color-scheme.
"""

BOARDUI_CSS = r"""
:root {
  color-scheme: light dark;
  --bg-full: #ffffff;
  --bg-primary: #ffffff;
  --bg-secondary: #f7f7f7;
  --bg-secondary-hover: #ebebeb;
  --bg-tertiary: #ebebeb;
  --text-primary: #0a0a0a;
  --text-secondary: #737373;
  --text-tertiary: #a3a3a3;
  --border: #ebebeb;
  --border-hover: #d4d4d4;
  --accent-400: #3392ff;
  --accent-500: #2e90fa;
  --accent-600: #1570ef;
  --accent-700: #175cd3;
  --gradient-primary: linear-gradient(180deg, var(--accent-500), var(--accent-600));
  --gradient-primary-hover: linear-gradient(180deg, var(--accent-400), var(--accent-500));
  --shadow-card: 0 1px 1px rgb(0 0 0 / .05);
  --shadow-md: 0 2px 4px -1px rgb(0 0 0 / .06), 0 4px 6px -1px rgb(0 0 0 / .10);
  --green: #12b76a;
  --red: #f04438;
  --radius-card: 24px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg-full: #121212;
    --bg-primary: #262626;
    --bg-secondary: #171717;
    --bg-secondary-hover: #262626;
    --bg-tertiary: #262626;
    --text-primary: #fafafa;
    --text-secondary: #a3a3a3;
    --text-tertiary: #737373;
    --border: #2e2e2e;
    --border-hover: #404040;
    --shadow-card: 0 1px 1px rgb(0 0 0 / .3);
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg-secondary); color: var(--text-primary);
  font-family: Inter, -apple-system, "Segoe UI", "Hiragino Sans",
               "Yu Gothic UI", system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.card {
  background: var(--bg-primary); border: 1px solid var(--border);
  border-radius: var(--radius-card); box-shadow: var(--shadow-card);
  padding: 20px;
}
.btn-primary {
  appearance: none; border: 0; cursor: pointer; color: #fff;
  background: var(--gradient-primary);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / .25), var(--shadow-md);
  border-radius: 12px; padding: 12px 20px;
  font-size: 15px; font-weight: 600; line-height: 1.35;
  transition: filter .15s, transform .05s;
}
.btn-primary:hover { background: var(--gradient-primary-hover); }
.btn-primary:active { transform: translateY(1px); }
.btn-secondary {
  appearance: none; cursor: pointer; color: var(--text-primary);
  background: var(--bg-primary); border: 1px solid var(--border);
  border-radius: 12px; padding: 10px 16px;
  font-size: 14px; font-weight: 500; box-shadow: var(--shadow-card);
  transition: background .15s, border-color .15s;
}
.btn-secondary:hover { background: var(--bg-secondary-hover); border-color: var(--border-hover); }
.pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600;
  background: var(--bg-tertiary); color: var(--text-secondary);
}
.pill .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--text-tertiary); }
.pill.on { background: color-mix(in srgb, var(--green) 14%, transparent); color: var(--green); }
.pill.on .dot { background: var(--green); box-shadow: 0 0 0 3px color-mix(in srgb, var(--green) 20%, transparent); }
.switch { position: relative; width: 44px; height: 24px; flex: none; cursor: pointer; }
.switch input { opacity: 0; width: 0; height: 0; position: absolute; }
.switch .track {
  position: absolute; inset: 0; border-radius: 999px;
  background: var(--bg-tertiary); border: 1px solid var(--border);
  transition: background .2s;
}
.switch .thumb {
  position: absolute; top: 3px; left: 3px; width: 18px; height: 18px;
  border-radius: 50%; background: #fff; box-shadow: var(--shadow-md);
  transition: transform .2s;
}
.switch input:checked ~ .track { background: var(--gradient-primary); border-color: transparent; }
.switch input:checked ~ .thumb { transform: translateX(20px); }
select, input[type=text] {
  width: 100%; appearance: none; color: var(--text-primary);
  background: var(--bg-primary); border: 1px solid var(--border);
  border-radius: 12px; padding: 10px 36px 10px 14px;
  font-size: 14px; font-weight: 500; box-shadow: var(--shadow-card);
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%23737373' stroke-width='2.4' stroke-linecap='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat; background-position: right 12px center;
}
select:focus, input:focus { outline: 2px solid var(--accent-500); outline-offset: 1px; }
input[type=range] { -webkit-appearance: none; appearance: none; height: 6px; border-radius: 999px;
  background: var(--bg-tertiary); outline: none; }
input[type=range]::-webkit-slider-thumb {
  -webkit-appearance: none; width: 22px; height: 22px; border-radius: 50%;
  background: #fff; border: 1px solid var(--border-hover); box-shadow: var(--shadow-md); cursor: pointer;
}
.meter { height: 8px; border-radius: 999px; background: var(--bg-tertiary); overflow: hidden; }
.meter > div {
  height: 100%; width: 0%; border-radius: 999px;
  background: linear-gradient(90deg, var(--green), #fdb022 78%, var(--red));
  background-size: 480px 100%; transition: width .12s linear;
}
.caption { font-size: 12px; font-weight: 600; letter-spacing: .04em;
  text-transform: uppercase; color: var(--text-tertiary); }
.muted { color: var(--text-secondary); }
"""

PANEL_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>iOS Speaker</title>
<style>__CSS__
  .wrap { max-width: 560px; margin: 0 auto; padding: 28px 20px 40px;
          display: flex; flex-direction: column; gap: 16px; }
  header { display: flex; align-items: center; gap: 12px; padding: 4px 4px 0; }
  .logo { width: 40px; height: 40px; border-radius: 12px; flex: none;
          background: var(--gradient-primary); display: grid; place-items: center;
          box-shadow: var(--shadow-md); }
  h1 { font-size: 18px; font-weight: 600; margin: 0; line-height: 1.4; }
  .sub { font-size: 13px; color: var(--text-secondary); }
  header .pill { margin-left: auto; }
  .qr-card { display: flex; gap: 20px; align-items: center; }
  .qr-box { background: #fff; border: 1px solid var(--border); border-radius: 16px;
            padding: 10px; flex: none; line-height: 0; }
  .qr-box img { width: 148px; height: 148px; }
  .qr-side { min-width: 0; display: flex; flex-direction: column; gap: 10px; }
  .url { font-family: ui-monospace, Consolas, monospace; font-size: 12.5px;
         color: var(--text-secondary); word-break: break-all;
         background: var(--bg-secondary); border: 1px solid var(--border);
         border-radius: 10px; padding: 8px 10px; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .stat .v { font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .stat .k { font-size: 12px; color: var(--text-secondary); margin-top: 2px; }
  .row { display: flex; align-items: center; gap: 12px; padding: 14px 0; }
  .row + .row { border-top: 1px solid var(--border); }
  .row .grow { flex: 1; min-width: 0; }
  .row .t { font-size: 15px; font-weight: 500; }
  .row .d { font-size: 13px; color: var(--text-secondary); margin-top: 1px; }
  #toggle { width: 100%; padding: 14px; font-size: 16px; border-radius: 14px; }
  #toggle.stop { background: var(--bg-primary); color: var(--red);
                 border: 1px solid var(--border); box-shadow: var(--shadow-card); }
  #toggle.stop:hover { background: color-mix(in srgb, var(--red) 8%, var(--bg-primary)); }
  details.card { padding: 0; overflow: hidden; }
  details summary { cursor: pointer; padding: 14px 20px; font-size: 14px;
                    font-weight: 500; color: var(--text-secondary); list-style: none; }
  details summary::-webkit-details-marker { display: none; }
  #log { margin: 0; padding: 0 20px 16px; font-family: ui-monospace, Consolas, monospace;
         font-size: 12px; line-height: 1.7; color: var(--text-secondary);
         white-space: pre-wrap; word-break: break-all; max-height: 220px; overflow: auto; }
  .warn { display: none; border-radius: 14px; padding: 12px 16px; font-size: 14px;
          font-weight: 500; color: var(--red);
          background: color-mix(in srgb, var(--red) 10%, transparent); }
  @media (max-width: 480px) { .qr-card { flex-direction: column; text-align: center; }
    .qr-side { align-items: center; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="logo"><svg width="22" height="22" viewBox="0 0 24 24" fill="none">
      <path d="M4 9v6h4l5 4V5L8 9H4Z" fill="#fff"/>
      <path d="M16 9c1.2 1.6 1.2 4.4 0 6M18.5 6.5c2.4 3.2 2.4 7.8 0 11"
            stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg></div>
    <div>
      <h1>iOS Speaker</h1>
      <div class="sub">Windowsの音をiPadで鳴らす</div>
    </div>
    <span class="pill" id="pill"><span class="dot"></span><span id="pillText">停止中</span></span>
  </header>

  <div class="warn" id="warn"></div>

  <section class="card qr-card">
    <div class="qr-box"><img id="qr" alt="QR"></div>
    <div class="qr-side">
      <div>
        <div style="font-size:16px;font-weight:600">iPadで読み取る</div>
        <div class="muted" style="font-size:13.5px;margin-top:2px">
          同じWi-Fiにつないで、カメラでQRを読むかURLを開く</div>
      </div>
      <div class="url" id="url">—</div>
      <div><button class="btn-secondary" id="copy">URLをコピー</button></div>
    </div>
  </section>

  <section class="card">
    <div class="stats">
      <div class="stat"><div class="v" id="receivers">0</div><div class="k">受信機</div></div>
      <div class="stat"><div class="v" id="level">—</div><div class="k">送信レベル dBFS</div></div>
      <div class="stat"><div class="v" id="comp">—</div><div class="k">音量補正</div></div>
    </div>
    <div class="meter" style="margin-top:16px"><div id="meterBar"></div></div>
    <div class="muted" id="deviceNow" style="font-size:13px;margin-top:10px">—</div>
  </section>

  <section class="card" style="padding-top:6px;padding-bottom:6px">
    <div class="row">
      <div class="grow">
        <div class="t">キャプチャする出力デバイス</div>
        <div class="d">既定デバイスなら出力切替に自動追従</div>
      </div>
    </div>
    <div style="padding-bottom:14px"><select id="device"></select></div>
    <div class="row">
      <div class="grow">
        <div class="t">Windows音量の自動補正</div>
        <div class="d">音量を下げてもiPad側は変わらない</div>
      </div>
      <label class="switch"><input type="checkbox" id="compensation">
        <span class="track"></span><span class="thumb"></span></label>
    </div>
    <div class="row">
      <div class="grow">
        <div class="t">Windows起動時に自動開始</div>
        <div class="d">ログインしたら常駐して配信</div>
      </div>
      <label class="switch"><input type="checkbox" id="autostart">
        <span class="track"></span><span class="thumb"></span></label>
    </div>
  </section>

  <button class="btn-primary" id="toggle">開始</button>

  <details class="card">
    <summary>ログ</summary>
    <pre id="log"></pre>
  </details>
  <div class="muted" style="text-align:center;font-size:12px" id="version"></div>
</div>
<script>
const token = new URLSearchParams(location.search).get('t') || '';
const $ = id => document.getElementById(id);
let running = false, deviceKey = '';

async function control(payload) {
  const r = await fetch('/api/control?t=' + token, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)});
  render(await r.json());
}
function render(s) {
  running = s.running;
  $('pill').className = 'pill' + (running ? ' on' : '');
  $('pillText').textContent = running ? '配信中' : '停止中';
  $('toggle').textContent = running ? '停止' : '開始';
  $('toggle').className = 'btn-primary' + (running ? ' stop' : '');
  $('url').textContent = s.url;
  $('qr').src = '/qr.svg?t=' + token + '&v=' + encodeURIComponent(s.url);
  $('receivers').textContent = s.receivers;
  $('level').textContent = s.level_db == null ? '—' : s.level_db.toFixed(0);
  $('comp').textContent = s.win_db == null ? '—'
    : '+' + s.comp_db.toFixed(0) + ' dB';
  const frac = s.level_db == null ? 0 : Math.max(0, Math.min(1, (s.level_db + 60) / 60));
  $('meterBar').style.width = (frac * 100) + '%';
  $('deviceNow').textContent = running ? ('キャプチャ中: ' + s.device) : '停止中';
  $('warn').style.display = s.muted ? 'block' : 'none';
  $('warn').textContent = s.muted ? 'Windowsがミュート中です。信号が無音のため復元できません。' : '';
  $('compensation').checked = s.compensation;
  $('autostart').checked = s.autostart;
  $('version').textContent = 'iOS Speaker ' + s.version;
  const key = JSON.stringify(s.devices) + '|' + s.device_index;
  if (key !== deviceKey) {
    deviceKey = key;
    $('device').innerHTML = s.devices.map(d =>
      `<option value="${d.index === null ? '' : d.index}"` +
      `${d.index === s.device_index ? ' selected' : ''}>${d.label}</option>`).join('');
  }
  $('log').textContent = (s.log || []).join('\n');
}
async function poll() {
  try {
    const r = await fetch('/api/status?t=' + token);
    render(await r.json());
  } catch (e) { $('pillText').textContent = '未接続'; }
}
$('toggle').onclick = () => control({action: running ? 'stop' : 'start'});
$('copy').onclick = async () => {
  await navigator.clipboard.writeText($('url').textContent);
  $('copy').textContent = 'コピーした';
  setTimeout(() => $('copy').textContent = 'URLをコピー', 1500);
};
$('device').onchange = e => control({action: 'set_device',
  index: e.target.value === '' ? null : Number(e.target.value)});
$('compensation').onchange = e => control({action: 'set_compensation', value: e.target.checked});
$('autostart').onchange = e => control({action: 'set_autostart', value: e.target.checked});
poll();
setInterval(poll, 600);
</script>
</body>
</html>
""".replace("__CSS__", BOARDUI_CSS)
