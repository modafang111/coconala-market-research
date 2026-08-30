# ココナラ市場調査ツール（MVP）

公開されているココナラの商品情報を、ログインせずに見られる範囲だけで集め、ジャンル・価格・評価から「売れていそうな商品」を把握するためのローカル実行ツールです。

自分の出品商品のアクセス解析ではありません。管理画面、トークルーム、購入者情報、非公開情報は扱いません。

- リポジトリ: `coconala-market-research`
- 想定配置: `D:\Dev\coconala-market-research`（以前の `C:\Dev\...` がある場合、初回実行時にこちらへ移します）
- 対象サイト: [https://coconala.com/](https://coconala.com/)
- Python: 3.11 以上 / Windows 10 または 11

---

## 概要

キーワードごとに公開検索結果（必要なら公開商品ページ）を読み、SQLite と CSV に履歴保存し、HTML レポートとメール要約を出します。同一 URL は同一商品として扱い、取得日時ごとの差分を比較できます。

初期キーワードは WordPress、ホームページ制作、SEO、集客、マーケティング、AI活用、ChatGPT、副業、資料作成、文章作成、ライティング、LP制作、Canva、自動化、Python です。

## できること

- 公開検索結果から、タイトル・URL・価格・販売者名・評価・レビュー件数・説明の一部・画像URL などを取得
- 公開商品ページが許可されている場合のみ、カテゴリ・販売者URL・お気に入り数・販売実績などを補完
- レビュー件数・価格帯・カテゴリ・キーワードの集計
- 前回からのレビュー増、価格変更、検索順位上昇、新規商品の抽出
- 売れていそうスコアによる注目商品トップ10
- CSV / SQLite / HTML レポートの保存
- SMTP 設定時のメール通知
- Windows タスク スケジューラへの日次登録

## できないこと

- ログインが必要な情報の取得
- 出品者管理画面、アクセス数、売上の内部数値の取得
- メッセージ、トークルーム、購入者情報、レビュー本文、レビュアー名の保存
- CAPTCHA 回避、bot 検知回避、短時間の大量アクセス
- robots.txt やパス許可リストにないページの取得
- 取得したデータの再配布・公開サイトへの転載

## 注意事項

- これは市場調査用の個人ローカルツールです。取得結果を第三者へ販売したり、サイトへ負荷をかける使い方はしないでください。
- HTML 構造は予告なく変わります。取れない項目は空のまま通し、理由はログに残します。
- ライブ取得は **オプトイン** です。初期状態では同梱のサンプル HTML だけを解析します。
- 利用規約と robots.txt は定期的に自分で再確認してください。本 README の記載は作成時点の観察結果です。

## 利用規約・robots.txt 確認の重要性

自動取得の前に、次を自分の目で確認してください。

| 確認先 | URL |
| --- | --- |
| robots.txt | https://coconala.com/robots.txt |
| ココナラ利用規約 | https://coconala.com/pages/terms_user |

### 2026-08-29 時点の確認結果（再確認必須）

**robots.txt（User-agent: *）**

- `/search`、`/services/{id}`、`/categories/{id}` は Disallow されていません。
- `/login`、`/mypage`、`/message`、`/talkrooms`、`/orders`、`/ratings`、出品作成系などは Disallow です。
- `?_rsc=` や `a8=` 付き URL、`technique_ids` の重複指定は Disallow です。
- `Crawl-delay: 5` は `Meta-ExternalAgent` 向けの記述です。本ツールはそれ以外でも **5秒以上** 間隔を空けます。

**利用規約**

- 作成時点の本文に「スクレイピング禁止」と明記した条項は見つかりませんでした。
- 一方で、サービスの運営妨害、不正アクセス、知的財産権の侵害は禁止されています。
- 規約は改定されます。ライブ取得を入れる前に最新版を読み、判断できない場合は取得しないでください。

本ツールの実装方針:

1. ライブ HTTP は `ALLOW_LIVE_FETCH=true` または `--live` のときだけ行う。
2. robots.txt が取れない・解釈できない場合はライブ取得を中止する（fail closed）。
3. 許可リスト外のパスは取得しない。
4. CAPTCHA やブロック画面を検知したらその URL をスキップする（突破しない）。
5. 固定の待機間隔のみ使う。検知回避のためのランダム化や偽装はしない。

---

## セットアップ手順

仮想環境 `.venv` は Git に含めません。ローカルに `D:\Dev\coconala-market-research` がまだ無い場合は、**`first_run.bat` だけ**用意してダブルクリックしてください。フォルダ作成、プログラム取得、仮想環境、初回実行までまとめて行います。

### Windows（フォルダがまだ無いとき）

1. Python 3.11 以上をインストールする（インストーラで PATH に追加する）
2. `first_run.bat` をデスクトップなど任意の場所に保存する
3. ダブルクリックする

bat の入手と起動は使わず、**普通の PowerShell**（管理者ではない。プロンプトが `C:\WINDOWS\system32` なら別の窓を開く）に次を貼ってください:

```powershell
$ps1 = "$env:TEMP\coconala_first_run.ps1"
Invoke-WebRequest -UseBasicParsing -OutFile $ps1 `
  'https://raw.githubusercontent.com/modafang111/coconala-market-research/cursor/install-path-d-drive-775c/scripts/first_run.ps1'
powershell -NoProfile -ExecutionPolicy Bypass -File $ps1
```

`first_run.bat` がやること:

1. `D:\Dev\coconala-market-research` を作る
2. GitHub からプログラム一式を取得する（Git が無ければ ZIP）
3. `.venv` を作ってパッケージを入れる
4. `.env` が無ければ作る
5. 毎日 2:00 のタスク `CoconalaMarketResearch` を登録する
6. デスクトップに実行・レポート・CSV・設定・フォルダ用の bat を作る
7. `python main.py --mode once` を 1 回実行する

このエージェントから、お使いの Windows デスクトップへ直接ファイルを置くことはできません。`first_run.bat` を一度保存して実行すると、その bat が残りのデスクトップファイルと定期実行までまとめて作ります。

完了後の出力先:

- CSV: `D:\Dev\coconala-market-research\data\processed`
- SQLite: `D:\Dev\coconala-market-research\data\processed\coconala.sqlite3`
- HTML: `D:\Dev\coconala-market-research\reports`

2 回目以降は、デスクトップの `ココナラ市場調査_今すぐ実行.bat` を使います。

### Windows（すでにフォルダがあるとき）

```bat
cd /d D:\Dev\coconala-market-research
setup.bat
run.bat
```

`setup.bat` がやること:

1. `.venv` を作成する
2. `requirements.txt` をインストールする
3. `.env` が無ければ `.env.example` から作る

手動で同じことをする場合:

```bat
cd /d D:\Dev\coconala-market-research
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
python main.py --mode once
```

テスト:

```bat
.venv\Scripts\activate
python -m pytest -q
```

### エージェント / Linux

```bash
chmod +x setup.sh
./setup.sh
.venv/bin/python main.py --mode once
```

## .env の設定方法

| 変数 | 初期値 | 意味 |
| --- | --- | --- |
| `SMTP_HOST` | 空 | 空ならメール送信をスキップ（プレビューファイルは作成） |
| `SMTP_PORT` | `587` | `465` のときは SMTPS |
| `SMTP_USER` / `SMTP_PASSWORD` | 空 | 認証が必要な場合のみ |
| `MAIL_FROM` | 空 | 未設定なら `SMTP_USER` を使う |
| `MAIL_TO` | `modafang111@gmail.com` | 通知先 |
| `RUN_MODE` | `once` | `once` / `daily` / `sample` |
| `ALLOW_LIVE_FETCH` | `false` | 公開ページへの HTTP 取得 |
| `FETCH_PRODUCT_DETAILS` | `false` | 商品詳細の追加取得 |
| `REQUEST_INTERVAL_SECONDS` | `5` | 5未満は自動で5に戻す |
| `MAX_PAGES_PER_KEYWORD` | `3` | キーワードあたり最大ページ |
| `MAX_ITEMS_PER_RUN` | `40` | 1回の最大商品数 |
| `HTML_BACKEND` | `requests` | JS 必須時のみ `playwright` |
| `SAVE_RAW_HTML` | `false` | 生 HTML を `data/raw` に保存 |

Gmail を使う場合はアプリパスワードを `SMTP_PASSWORD` に入れ、`SMTP_HOST=smtp.gmail.com`、`SMTP_PORT=587` を設定します。通常のアカウントパスワードは使わないでください。

## 公開ページから実際に取得する

ログインはしません。robots.txt で許可されている公開検索・公開商品ページだけを、5秒以上の間隔で取ります。

今の PowerShell にこれを貼ってください。数分かかります。

```powershell
Set-Location D:\Dev\coconala-market-research
.\.venv\Scripts\python.exe main.py --mode once --live --fetch-details --max-pages 1 --max-items 20 --keywords "WordPress,SEO,集客,AI活用,ライティング"
```

終わったら `D:\Dev\coconala-market-research\reports` の最新 HTML を開いてください。

毎日 2:00（業務時間外）にタスク `CoconalaMarketResearch` が公開ページを取ります。上限は 1ページ・20件、間隔は 5秒以上です。

## 手動実行方法
python main.py
python main.py --mode once
python main.py --mode sample
python main.py --mode daily
python main.py --keywords "WordPress,SEO,集客"
python main.py --max-pages 3
python main.py --max-items 20
python main.py --live
python main.py --live --fetch-details --keywords "WordPress" --max-pages 1 --max-items 10
```

`--mode daily` はプロセスを常駐させ、`.env` の `DAILY_RUN_AT`（初期 02:00）に実行します。Windows ではタスク スケジューラ（下記）を推奨します。

ライブ取得を有効にする前に、robots.txt と利用規約を再確認し、間隔と上限を広げすぎないでください。

## タスクスケジューラー登録方法

1. 先に `first_run.bat` を実行する（タスク登録もここで行う）。
2. 時刻を変える場合だけ `scheduler_register.bat` の `START_TIME` を直して再実行する。

```bat
scheduler_register.bat
```

登録されるタスク名は `CoconalaMarketResearch` です。毎日 2:00 に `run_daily.bat` が公開ページを取得し、ログを `logs` に残します。

確認:

```bat
schtasks /query /tn "CoconalaMarketResearch" /fo LIST /v
```

削除:

```bat
schtasks /delete /tn "CoconalaMarketResearch" /f
```

## 出力ファイルの場所

| 種類 | 場所 |
| --- | --- |
| SQLite | `data/processed/coconala.sqlite3` |
| CSV | `data/processed/products_YYYYMMDD_HHMMSS.csv` |
| HTML レポート | `reports/report_YYYYMMDD_HHMMSS.html` |
| メール本文プレビュー | `reports/last_notification_YYYYMMDD_HHMMSS.txt` |
| 実行ログ | `logs/run_YYYYMMDD_HHMMSS.log` |
| 日次 bat ログ | `logs/run_daily_YYYYMMDD_HHMMSS.log` |
| スキップ理由 | SQLite の `skip_logs` と実行ログ |

SQLite テーブル:

- `products` … URL 単位の商品マスタ（`first_seen_at` / `last_seen_at`）
- `product_snapshots` … 取得日時ごとの履歴
- `run_logs` … 実行結果
- `skip_logs` … 取得しなかった URL と理由

## メール通知設定

実行のたびに本文プレビューを `reports/last_notification_*.txt` に保存します。送信は `src/notify.py` が行います。

**line-stamp-auto などで使っている共通通知関数があれば、アプリパスワードは不要です。** 同じ関数を探して呼びます。

探す場所の例:

- `COMMON_NOTIFY_PATH`（.env でフルパス指定）
- `D:\Dev\lib\email_sender.py`（他ツール共通。line-stamp-auto などからも利用）
- `D:\Dev\lib\LibSendEmail.py`
- `D:\Dev\line-stamp-auto` 配下の `notify.py` / `mail.py` / `send_mail.py`
- `D:\Dev\common\notify.py`

関数名は `send_notification` / `send_mail` / `notify` など。見つからないときだけ SMTP（Gmail アプリパスワード）に落ちます。

手元で関数の場所を確認する:

```powershell
Get-ChildItem -Path D:\Dev\line-stamp-auto, D:\Dev\common -Recurse -Include notify.py,mail.py,send_mail.py,mail_notify.py -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty FullName
```

パスが分かったら `.env` に書きます。

```
COMMON_NOTIFY_PATH=D:\Dev\line-stamp-auto\src\notify.py
MAIL_TO=modafang111@gmail.com
```

そのあと `send_test_mail.bat` で確認します。

SMTP 予備（共通関数が無いときだけ）:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=modafang111@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx
MAIL_FROM=modafang111@gmail.com
MAIL_TO=modafang111@gmail.com
```

通知に含まれる内容:

- 実行日時、取得件数、新規検出商品数
- レビュー件数が増えた商品、価格変更、ランキング／検索順位の変動
- 注目商品トップ10、注目カテゴリ、注目キーワード
- 前回との差分
- CSV と HTML レポートの保存場所

## 売れていそうスコア

```
score = レビュー件数 * 3 + 評価 * 10 + お気に入り数 * 1 + 販売実績数 * 5
```

取得できない項目は 0 として計算し、例外では止めません。

## トラブルシューティング

| 症状 | 確認すること |
| --- | --- |
| フォルダが無い | デスクトップの `first_run.bat` をダブルクリックする |
| アクセス権がありません | 管理者の PowerShell（`C:\WINDOWS\system32`）ではなく、普通の PowerShell で再実行する。インストーラは別ドライブへはコピーし、元フォルダが消せなくても続行します |
| `No module named 'src'` | `D:\Dev` へのコピーが途中で止まっています。同じ PowerShell 手順をもう一度実行する。`C:\Dev\coconala-market-research` が残っていればそこから補完します |
| Python が見つからない | Python 3.11 以上を入れ、PATH に追加する。ターミナルを開き直してから再実行 |
| Git が無い | `first_run.bat` は ZIP 取得に切り替えます。それでも失敗するなら Git を入れて再実行 |
| 商品が 3 件だけ | ライブ取得がオフで、サンプル HTML を読んでいる |
| ライブなのに 0 件 | `logs` と `skip_logs`。robots.txt 失敗、HTTP エラー、構造変更の可能性 |
| CAPTCHA / ブロック | 突破しません。間隔を広げ、回数を減らし、時間を空ける |
| メールが来ない | line-stamp-auto の通知 py が見つかっていない。PowerShell で `notify.py` の場所を探し、`.env` に `COMMON_NOTIFY_PATH=` で書く。本文は `reports/last_notification_*.txt` |
| タスクが動かない | 先に `first_run.bat` または `setup.bat` を済ませる。`logs\run_daily_*.log` を見る |
| 文字化け | CSV は UTF-8 BOM 付き。Excel で開いてください |
| Playwright エラー | 初期構成では不要。使う場合のみ `pip install playwright` と `playwright install chromium` |

HTML のクラス名が変わったときは `src/parser.py` 先頭の `SELECTORS` だけを直してください。

## 今後の拡張案

- 許可されたカテゴリページ・ランキングページの追加（パスが確認できてから）
- セレクタの外部 YAML 化
- 週次の価格帯レポート
- Playwright は「requests で本文が空のときだけ」に限定した自動切替
- 公式 API やデータ提供がある場合はスクレイピングからの移行

---

実装の安全側の初期値: アクセス間隔 5 秒以上、キーワードあたり最大 3 ページ、1 実行 40 件、ライブ取得オフ。判断できないページは取得せず、理由を残します。
