# cycling_meter

エアロバイクの回転数を Raspberry Pi Zero 2 W で計測し、電子ペーパーとWeb画面に表示するツールです。

- 表示する値：距離・速度・消費カロリー・ケイデンス（1分あたりの回転数）・経過時間
- 電子ペーパー：Waveshare 2.13inch e-Paper HAT (V4)
- Web画面：`http://<ラズパイのIPアドレス>:5000`（IPアドレスは電子ペーパーに表示されます）

## 構成

プログラムは1つのプロセス（`src/cycling_meter.py`）で動きます。

| ファイル | 役割 |
|---|---|
| `src/cycling_meter.py` | 起動するのはこれだけ。GPIOのボタンを設定し、電子ペーパーとWebサーバーをスレッドで動かし、メインループで値を計算・保存する |
| `src/meter.py` | 回転数・経過時間などの状態を持ち、表示用の値を計算する。保存と読み込みも行う |
| `src/display.py` | 電子ペーパーに描画する |
| `src/web.py` | Web画面とAPI（Flask） |
| `src/config.py` | ピン番号・係数・間隔などの設定 |
| `templates/` | Web画面（HTML・CSS・JavaScript） |
| `option/cycling-meter.service` | systemd の設定ファイル |

計測値は `log/cycling_data.json` に10秒ごとと終了時に保存され、再起動すると続きから数えます。

## 配線

GPIOとGNDの間に、スイッチ類をつなぎます（内部プルアップを使うので抵抗は不要）。

| 機能 | GPIO (BCM) | 物理ピン | 動作 |
|---|---|---|---|
| 回転センサー | GPIO20 | 38 と GND | 1回の信号を1回転として数える |
| リセット | GPIO5 | 29 と GND（25） | 押すと計測値を0に戻す |
| 電源OFF | GPIO19 | 35 と GND（39） | **1秒長押し**でデータを保存してからシャットダウン |
| 電源ON | GPIO3 | 5 と GND（9） | 停止中に押すと起動する（Raspberry Pi 本体の機能。プログラムは関与しない） |

電子ペーパーは HAT としてGPIOヘッダーに挿します（SPIとGPIO17・18・24・25を使用）。

## セットアップ

### 1. OSの設定とパッケージ

```bash
sudo raspi-config nonint do_spi 0   # SPIを有効にする
sudo apt install python3-gpiozero python3-flask python3-pil python3-spidev python3-lgpio
```

### 2. リポジトリに含まれていないファイル

| 置き場所 | 内容 |
|---|---|
| `src/lib/waveshare_epd/` | Waveshare の e-Paper ライブラリ。[waveshareteam/e-Paper](https://github.com/waveshareteam/e-Paper) の `RaspberryPi_JetsonNano/python/lib/waveshare_epd` をコピーする |
| `src/pic/Font.ttf`、`src/pic/Font_bold.ttf` | 日本語の表示に使うフォント（通常・太字）。電子ペーパーとWeb画面の両方で使う |

### 3. シャットダウンの権限

電源OFFボタンは `sudo shutdown -h now` を実行します。実行するユーザーが、パスワードなしで `shutdown` を実行できる必要があります。Raspberry Pi OS の最初のユーザーは標準で可能です。それ以外のユーザーの場合は、`sudo visudo -f /etc/sudoers.d/cycling-meter` で次の1行を追加します。

```
<ユーザー名> ALL=(ALL) NOPASSWD: /usr/sbin/shutdown
```

### 4. 自動起動（systemd）

```bash
# <user> と <repo> を、自分のユーザー名とこのリポジトリのパスに書き換えてからコピーする
sudo cp option/cycling-meter.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cycling-meter
```

プログラムが落ちると、systemd が5秒後に自動で再起動します。

## 使い方

| やりたいこと | 方法 |
|---|---|
| 値を見る | 電子ペーパー、または Web画面 `http://<IPアドレス>:5000` |
| 計測値を0に戻す | リセットボタン、または Web画面の「リセット」 |
| 電源を切る | 電源OFFボタンを1秒長押し |
| 電源を入れる | 電源ONボタン |
| 停止・起動・状態の確認 | `sudo systemctl stop / start / status cycling-meter` |
| ログを見る | `journalctl -u cycling-meter`（追いかけるなら `-f`） |
| 詳しいログを出す | `sudo systemctl edit cycling-meter` で `[Service]` に `Environment=LOG_LEVEL=DEBUG` を追加し、再起動する。回転ごとの間隔などが出る |

開発時に手前で動かす場合は、サービスを止めてから `./run.sh` を実行します（Ctrl+C で終了）。

GPIOのないPCでも、次のようにすると Web画面だけ確認できます（電子ペーパーは無効になり、回転は数えません）。

```bash
GPIOZERO_PIN_FACTORY=mock python3 src/cycling_meter.py
```

## 計算式

設定値は `src/config.py` にあります。

| 値 | 計算 |
|---|---|
| 距離 [km] | 回転数 × 4.45m ÷ 1000 |
| ケイデンス [rpm] | 直近10秒間の回転数 ÷ 10秒 × 60 |
| 速度 [km/h] | ケイデンス × 4.45m × 60 ÷ 1000 |
| 消費カロリー [kcal] | 回転数 × 0.065 |
| 経過時間 | プログラムが動いていた時間の合計（電源が切れていた時間は数えない）。24時間を超えると日数だけを表示 |

最後の信号から0.1秒以内に来た信号は、センサーのチャタリング（実測で1〜100ミリ秒の信号の連続）とみなして数えません。
