# 東方錦上京 嘘パッチノートbot

毎日1回、Discordのチャンネルに東方錦上京の「嘘のパッチ情報」を投稿します。
Python標準ライブラリだけで動き、Discord Webhookで投稿します（botトークン不要）。

## 1. Webhook URL を作る
Discord でチャンネルの「設定 → 連携サービス → ウェブフック → 新しいウェブフック」→「URLをコピー」。

## 2-A. GitHub Actions で毎日動かす（サーバー不要・おすすめ）
1. このフォルダを GitHub のリポジトリに push（`.github/workflows/daily.yml` も含める）
2. リポジトリの Settings → Secrets and variables → Actions → New repository secret
   - Name: `DISCORD_WEBHOOK_URL` / Secret: コピーしたURL
3. Actions タブ → daily-fake-patch → Run workflow で試し撃ち
4. 以後、毎日 09:07 JST ごろに自動投稿（GitHub側の混雑で数分〜数十分遅れることあり）

※ 60日間リポジトリに動きがないと、GitHub が定期実行を自動停止します。止まったら Actions タブから再度有効化してください。

## 2-B. 自分のPC/サーバーの cron で動かす
```
7 9 * * * DISCORD_WEBHOOK_URL='https://discord.com/api/webhooks/...' /usr/bin/python3 /path/to/fake_patch.py
```

## 投稿間隔
毎日起動しますが、投稿するのは「投稿日」だけです。投稿日は `START_DATE`（初期値 2026/11/27）から 1〜28日のランダムな間隔で決まります。
- 次の投稿予定を見る: `python fake_patch.py --schedule 10`
- 間隔を変える: `fake_patch.py` の `INTERVAL_MIN` / `INTERVAL_MAX`
- 予定日の並びを変える: `INTERVAL_SEED` を変更（GitHubのSecrets/Variablesで環境変数として渡すと、コードを見ても予定が分からなくなります）
- Actionsタブからの手動実行は、投稿日でなくても必ず投稿します

## 今すぐテスト投稿する
- GitHub: Actionsタブ → daily-fake-patch → Run workflow → mode で `test` を選んで実行
- 手元: `DISCORD_WEBHOOK_URL='https://discord.com/api/webhooks/...' python fake_patch.py --test`

`--test` はタイトルに【テスト】が付き、実行するたびに違う内容になります。
今日の本番と同じ内容を投稿したいときは `--force`（GitHubでは mode=`force`）。

## 投稿せずに中身だけ見る
```
python fake_patch.py --dry-run --test
python fake_patch.py --dry-run
python fake_patch.py --dry-run --date 2026-12-25
```

## カスタマイズ
`fake_patch.py` 上部の `BALANCE` / `BUGFIX` / `NEW` / `KNOWN` にテンプレ文を足すだけでネタが増えます。
使える差し込み: `{p}`自機 `{s}`異変石 `{b}`ボス `{st}`ステージ `{d}`難易度 `{t}`何か `{v}`変な値 `{n}`数字

Webhook URL は秘密にしてください（知っている人は誰でもそのチャンネルに投稿できます）。
