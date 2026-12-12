# iOS Speaker

**Turn an iPhone or iPad into a wireless speaker for Windows.**
Low-latency (~80 ms) system-audio streaming over your LAN — no Bluetooth
(iOS can't act as a Bluetooth speaker), no AirPlay (its ~2 s buffer makes
it unusable for video and games), no app install on the iOS side: the
receiver is a web page served by the Windows app itself.

[English README](README.en.md) / 日本語は以下


Windowsのシステム音声を、同じWi-Fi経由でiPhone / iPadのSafariから鳴らすソフトウェア。
BluetoothではiPhone/iPadをスピーカー化できないため、LAN経由で流す。
VB-CABLEもSonoBusも不要。無料で無制限。

```
Windowsの音 → WASAPIループバック → WebSocket (LAN) → iPad Safari → スピーカー
```

## 使い方

1. WindowsとiPadを同じWi-Fi（同じLAN）につなぐ。Windowsは有線接続だと安定する。
2. Windowsで `start.bat` をダブルクリック（初回だけ必要ライブラリを自動インストール）。
   - Windowsファイアウォールの許可ダイアログが出たら「プライベートネットワーク」を許可。
3. パネルに表示されるQRコードをiPadのカメラで読む（またはURLをSafariで開く）。
4. 「再生開始」をタップ。Windowsの音がiPadから出る。

URLのトークンは `config.json` に保存され、次回以降も同じURLになる。
iPad側でホーム画面に追加しておくと、次からワンタップで開ける。

## 機能

- **コントロールパネル**: BoardUIのデザイン言語で作ったWeb UIをネイティブウィンドウ
  （pywebview）で表示。QR・デバイス選択・レベルメーター・受信機数・ログ。
  ライト/ダーク自動切替。受信ページも同じデザイン
- **二重起動防止**: もう一度起動すると既存インスタンスのパネルを開くだけ。
  ポートが他アプリに使われていたら次のポートへ自動でずれる
- **Windows音量の自動補正**: マスター音量をCOMで読み、逆数ゲインで打ち消す（上限+24dB）。
  Windowsの音量を下げてもiPad側の音量は変わらない
- **既定デバイス追従**: Windowsの出力先を切り替えると自動でキャプチャを張り替える
- **トレイ常駐**: ウィンドウを閉じても配信継続。トレイアイコンから開く/終了
- **自動起動**: Windows起動時に自動開始（チェックボックス）
- **設定保存**: `config.json`（ポート・トークン・デバイス・補正・自動起動）
- 受信側: バッファ/音量設定を保存、バッファ実測・往復遅延・音切れ表示、自動再接続

## exe化

`build.bat` を実行すると `dist\iOSSpeaker.exe`（単一ファイル）ができる。
Pythonのない環境でも動く。設定はexeと同じフォルダの `config.json` に保存される。

## 調整

- **バッファ**スライダー（iPad側）: 小さいほど低遅延、音切れしたら上げる。初期値80ms。
  動画なら80ms前後、カジュアルなゲームは40〜60msを試す。競技系・音ゲーには向かない。
- iPadは横向きに立てて、両端のスピーカーを塞がない置き方が音質ベスト。

## 聞こえないとき

- **iPadのサイレントモードを切る。** iOSはWeb Audioを着信音チャンネルに流すため、
  サイレントモードでミュートされる（回避API入りだが、切るのが確実）。
- **Windowsがミュート**だと信号自体が無音で、自動補正でも復元できない
  （GUIに「Windowsミュート中！」と出る）。
- iPadの音量ボタンと出力先（AirPods等に飛んでいないか）も確認。
- WindowsとiPadが別セグメント（1階/2階ルーター跨ぎ等）だと届かないことがある。
  同じSSID・同じLANで試す。

## 注意・既知の制約

- **Safariを前面に開いておく必要がある。** 画面ロックや別アプリに切り替えると止まる
  （Wake Lockは試みる）。バックグラウンド再生が必須ならSonoBus構成の方が向く。
- PCスピーカーからも同時に音が出る（ループバックは「出ている音のコピー」）。
  消したい場合は物理スピーカーの音量を下げるか、Windowsの出力先を
  モニターのHDMIなど使っていないデバイスに切り替える（自動追従する）。
- 音声は無圧縮PCM（48kHzステレオで約1.5Mbps）。LAN内だけを流れる。
  トークン付きURLを知らない人は聴けない。

## コマンドライン版

```
py sender.py                  通常起動（QRをコンソール表示）
py sender.py --demo           テストトーン（配線確認用）
py sender.py --list-devices   ループバックデバイス一覧
py sender.py --device-index N 特定デバイスを掴む
py sender.py --port 9000      ポート変更
py sender.py --new-token      トークン再生成
py sender.py --no-compensation 音量自動補正を無効化
```

## 仕組みメモ

- 送信: PyAudioWPatch の WASAPI ループバックで出力デバイスを掴み、
  10msフレームの16bit PCMをWebSocketでブロードキャスト。
  無音時にキャプチャが止まるWASAPIの癖は、無音レンダーストリーム＋
  送信側の無音フレーム補完で回避。
- 音量補正: `IAudioEndpointVolume` を生COM（ctypes）で読み、dB値の逆数を
  ゲインとして適用。追加依存なし。
- 受信: Web Audio でフレームをスケジュール再生。ジッターバッファは
  再生速度の微調整（±3%）で目標値に寄せるドリフト補正付き。
  AudioWorkletはHTTPS必須でLANのHTTPでは使えないためスケジュール再生方式。

## ライセンス

MIT（LICENSE参照）。依存: PyAudioWPatch / qrcode / Pillow / pystray / pywebview。UIのデザイン言語は BoardUI (MIT) のトークンに基づく。
