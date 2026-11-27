#!/usr/bin/env python3
"""
東方錦上京 〜 Fossilized Wonders. の「嘘パッチノート」を生成して
Discord の Webhook に投稿するスクリプト。

・外部ライブラリ不要（Python 3.8+ 標準ライブラリのみ）
・日付をシードにしているので、同じ日に何度実行しても同じ内容になる
・cron / GitHub Actions などで1日1回実行する想定

使い方:
  python fake_patch.py --dry-run          # 投稿せずに標準出力へ
  DISCORD_WEBHOOK_URL=... python fake_patch.py
"""

import argparse
import datetime as dt
import json
import os
import random
import sys
import urllib.request

JST = dt.timezone(dt.timedelta(hours=9))
RELEASE_DATE = dt.date(2025, 8, 17)  # コミックマーケット106 頒布日

# ── 投稿間隔 ──
# START_DATE を初回として、そこから MIN〜MAX 日のランダムな間隔で投稿日が決まる。
# 毎日実行しても「今日が投稿日でなければ何もしない」ので、状態ファイルは不要。
START_DATE = dt.date(2026, 11, 27)
INTERVAL_MIN = 1
INTERVAL_MAX = 28
# 投稿日の並びを変えたいときはこの値（または環境変数 INTERVAL_SEED）を変える
INTERVAL_SEED = os.environ.get("INTERVAL_SEED", "kinjoukyou")

# ───────────────────────── 素材 ─────────────────────────

PLAYERS = ["博麗霊夢", "霧雨魔理沙"]

STONES = [
    "スカーレットデビル", "クリーチャーレッド", "イエローサブタレニアン",
    "インペリシャブルムーン", "ビーストハードネス", "シントイズムウィンド",
    "ブルーシーズン","コモン魔石"
]

BOSSES = ["ユイマン・浅間", "道神馴子", "塵塚ウバメ", "綿月豊姫", "磐永阿梨夜", "渡里ニナ","封獣チミ"]

STAGES = ["Stage1", "Stage2", "Stage3", "Stage4", "Stage5", "Stage6", "Extra"]

DIFFS = ["Easy", "Normal", "Hard", "Lunatic"]

THINGS = [
    "異変敵ゲージ", "異変石の欠片", "ボムの欠片", "残機の欠片", "グレイズ判定",
    "当たり判定", "陰陽玉", "小ピラミッド型の敵", "菱形の石", "緑クナイ弾",
    "米弾", "へにょりレーザー", "異変攻撃", "スペルプラクティス", "リプレイ保存",
    "タイトル画面のBGM", "ポーズメニュー", "エンディングのスタッフロール",
    "マスタースパーク", "夢想封印", "妖精", "幽霊", "Pアイテム","ZUN"
]

FUNNY_VALUES = [
    "{RAND}倍", "0.7倍", "ちょうど1.0001倍", "πフレーム", "本人の気分次第",
    "今月の2軒目ラジオでZUNが飲んだビールの量に比例", "月齢に連動", "プレイヤーの年収に比例",
    "前日の湿度×{RAND}", "8フレーム（固定、ただし長く感じる）",
]

# ── 各カテゴリのテンプレ。{p}=自機 {s}=異変石 {b}=ボス {st}=ステージ
#    {d}=難易度 {t}=何か {v}=変な値 {n}=数字
BALANCE = [
    "{p}の{t}の性能を{v}に調整しました。",
    "異変石「{s}」の異変攻撃の持続時間を{n}秒延長しました。代わりに使用中は{p}が少し眠そうになります。",
    "{b}の通常攻撃の弾数を{n}%削減しました。{b}本人からは不満の声が届いています。",
    "{d}における{t}の出現数を{v}にしました。",
    "{p}の低速移動速度がわずかに速すぎたため、{v}に修正しました。",
    "異変石「{s}」をメインに設定した際、{t}がたまに挨拶してくる仕様を追加しました。",
    "{st}道中の{t}の撃ち返しを、撃ち返しの撃ち返しに変更しました。",
    "{b}のスペルカードの名前が長すぎたため、{n}文字以内に収まるよう本人に頼みました。",
    "{p}のボムの無敵時間を{n}.{n2}秒にしました。体感ではもっと短いです。",
]

BUGFIX = [
    "{st}で{t}が画面外から帰ってこなくなる不具合を修正しました。",
    "{b}が稀にスペルカード宣言を噛む不具合を修正しました。",
    "{p}が{t}を拾うと稀に{s}になる不具合を修正しました。",
    "異変石「{s}」と「{s2}」を同時に装備すると喧嘩を始める不具合を修正しました。",
    "{d}を選ぶと、なぜか{d2}の弾幕が出る場合がある問題を修正しました。",
    "リプレイ再生時に{p}が勝手にアドリブを入れる不具合を修正しました。",
    "{st}のBGMがたまに1.03倍速になる不具合を修正しました。誰も気づいていませんでした。",
    "{t}の当たり判定が見た目より{n}ドット大きかった問題を修正しました（今度は{n2}ドット小さくなりました）。",
    "Shiftキーを押しながらポーズすると{b}の表情が変わる不具合を修正しました。可愛かったので一部残しています。",
]

NEW = [
    "新難易度「{d}+」を追加しました。{d}と何が違うのかは開発者にも分かりません。",
    "異変石「{s}」の新しいフレーバーテキストを追加しました。より意味深になっています。",
    "{st}クリア時、{b}が感想をひとこと言うようになりました。",
    "オプション画面に「{t}を拝む」ボタンを追加しました。効果はありません。",
    "{p}が{n}回連続で被弾すると、{b}が少し手加減してくれるようになりました（{d}のみ）。",
    "実績「{t}を{n}{unit}集めた」を追加しました。",
    "新しい異変石「{fake_stone}」を追加しました。モチーフ作品は不明です。",
]

KNOWN = [
    "{st}で{t}が多すぎて処理落ちする場合があります。仕様です。",
    "{b}が強すぎるという報告をいただいていますが、強いのは仕様です。",
    "{p}が{t}に話しかけても返事がありません。",
    "異変石「{s}」の効果が説明文と微妙に違う気がする件は、現在調査中です（調査担当: {b}）。",
]

VULN = [
    "{st}で{t}を{n}回グレイズすると、異変石の欠片を無限に生成できる問題を修正しました。",
    "異変石「{s}」の異変攻撃中に{p}の当たり判定が一時的に消失する問題を修正しました。",
    "{b}のスペルカード名に細工した文字列を入れると、{b2}の弾幕を実行できる問題を修正しました。",
    "リプレイファイルを改ざんすると、{p}の残機を{n}億機にできる問題を修正しました。",
    "聖域の結界を{t}経由で外側から開けられる問題を修正しました。",
    "異変敵ゲージがオーバーフローして負の値になり、異変敵が{n}体同時に湧く問題を修正しました。",
    "ポーズ中に{t}を連打すると、{d}のスコアを{d2}に書き換えられる問題を修正しました。",
    "{b}が{p}の賽銭箱の中身にアクセスできてしまう権限昇格の問題を修正しました。",
    "異変石「{s}」と「{s2}」を同時に装備すると、隣の作品のセーブデータを読めてしまう問題を修正しました。",
    "{st}のBGMを逆再生すると任意のスペルカードが宣言される問題を修正しました。",
]

# CVSSベクトルの各項目（ネタ用。本物の計算式とは関係ありません）
CVSS_AV = ["幻想郷", "聖域", "博麗神社", "外の世界", "夢の世界"]
CVSS_AC = DIFFS
CVSS_PR = ["なし", "妖精", "巫女", "魔法使い", "神"]
CVSS_UI = ["グレイズ", "被弾", "ボム", "なし", "お賽銭"]

FAKE_STONE_A =["サイバー", "ノスタルジック", "メディスン", "ハイパー", "ネオ", "ロスト", "ミッドナイト","ルナ","サニー","スター","チルノ","大","リリー","クラウン","エタニティ","摩多羅","残りは少ないよ","ASいじっぱり","エターナル","シークレット","キング","メタリック","エステティック","{RAND}回目の","アンダー","スカーレット","フォー","インペリシャブル","シントイズム","クリーチャー","ウルトラ","スノー","ブルー","イエロー","ビースト","アベンジャーズ","オメガ","アルファ","ビブラニウム","Ζ","インフィニティ","マインド","タイム","パワー","リアリティ","スペース","ソウル","デビル","アンディファインド","デザイア",]
FAKE_STONE_B = ["ラクーン", "テンプラ", "サンセット", "バンブー", "ゴースト", "サケ", "メランコリー","チャイルド","ホワイト","便","チルノ","ミルク","サファイア","妖精","ピース","ラルバ","順也","ガンダム","ギドラ","ストーン","残りは少ないよ","あなたの寿命","13","{RAND}","ノーレッジ","エメラルド","クリスタル","ムーン","サン","ポーラースター","ポラリス","エンドゲーム","ルビー","アベンジャーズ","レッド","ドゥームズデイ","ビブラニウム","アダマンチウム","ヒヒイロカネ","ΖΖ","ストーン","デビル","マン","ブロッサム","シーズン","サブタレイニアン","ハードネス","ウィンド","オブジェクト",]
UNITS = ["個", "枚", "回", "フレーム", "ドット"]

TAGLINES = [
    "今回もZUNはビールを片手に修正しました。",
    "このパッチで幻想郷のバランスがより一層保たれます。",
    "前回のパッチで発生した不具合は、今回のパッチで別の不具合に置き換わりました。",
    "なお、このパッチは聖域の許可を得ています。",
    "パッチの適用には異変石の欠片が{n}個必要です。",
    "文々。新聞の一面にも載る予定です。",
]

# ─────────────────────── 生成ロジック ───────────────────────


def fill(tpl: str, rng: random.Random) -> str:
    d1, d2 = rng.sample(DIFFS, 2)
    s1, s2 = rng.sample(STONES, 2)
    b1, b2 = rng.sample(BOSSES, 2)
    return tpl.format(
        p=rng.choice(PLAYERS),
        s=s1, s2=s2,
        b=b1, b2=b2,
        st=rng.choice(STAGES),
        d=d1, d2=d2,
        t=rng.choice(THINGS),
        v=rng.choice(FUNNY_VALUES),
        n=rng.randint(2, 99),
        n2=rng.randint(1, 9),
        unit=rng.choice(UNITS),
        fake_stone=rng.choice(FAKE_STONE_A) + rng.choice(FAKE_STONE_B),
        RAND = random.randint(0,1000)
    )


def version_for(day: dt.date) -> str:
    days = max((day - RELEASE_DATE).days, 0)
    minor = days // 26
    letter = chr(ord("a") + days % 26)
    return f"ver 1.{minor:02d}{letter}"


def severity(score: float) -> str:
    # CVSS v3 の深刻度区分に合わせる
    if score == 0:
        return "なし"
    if score < 4.0:
        return "Low"
    if score < 7.0:
        return "Medium"
    if score < 9.0:
        return "High"
    return "Critical"


def vuln_lines(day: dt.date, rng: random.Random) -> list:
    """脆弱性修正セクション。CVE番号とCVSSスコア付き。"""
    lines = ["**🔒 脆弱性の修正**"]
    for i, tpl in enumerate(rng.sample(VULN, rng.randint(1, 2))):
        # 実在のCVEと番号が被らないよう「GENSOKYO」を挟んだ架空形式にしている
        cve = f"CVE-GENSOKYO-{day.year}-{day:%m%d}{i + 1}"
        score = 10.0 if rng.random() < 0.08 else round(rng.uniform(2.0, 9.9), 1)
        vector = (
            f"AV:{rng.choice(CVSS_AV)}/AC:{rng.choice(CVSS_AC)}/"
            f"PR:{rng.choice(CVSS_PR)}/UI:{rng.choice(CVSS_UI)}"
        )
        lines.append(f"・`{cve}` — CVSS **{score:.1f}**（{severity(score)}）")
        lines.append(f"　{fill(tpl, rng)}")
        lines.append(f"　`{vector}`")
    lines.append("")
    return lines


def build_patch(day: dt.date) -> dict:
    rng = random.Random(day.isoformat())
    sections = [
        ("⚖️ バランス調整", BALANCE, rng.randint(2, 3)),
        ("🐛 不具合修正", BUGFIX, rng.randint(2, 4)),
        ("✨ 新要素", NEW, rng.randint(1, 2)),
        ("⚠️ 既知の問題", KNOWN, 1),
    ]
    lines = vuln_lines(day, rng)
    for title, pool, k in sections:
        lines.append(f"**{title}**")
        for tpl in rng.sample(pool, k):
            lines.append(f"・{fill(tpl, rng)}")
        lines.append("")
    lines.append(f"_{fill(rng.choice(TAGLINES), rng)}_")

    return {
        "username": "錦上京 パッチノート（嘘）",
        "embeds": [{
            "title": f"東方錦上京 {version_for(day)} 更新内容",
            "description": "\n".join(lines),
            "color": 0xC9A227,
            "footer": {"text": f"{day:%Y/%m/%d} ※これはジョークです。実在のパッチとは一切関係ありません。"},
        }],
        "allowed_mentions": {"parse": []},
    }


def post_days():
    """START_DATE から始まる投稿日を順に返すジェネレータ。"""
    rng = random.Random(f"interval:{INTERVAL_SEED}")
    day = START_DATE
    while True:
        yield day
        day += dt.timedelta(days=rng.randint(INTERVAL_MIN, INTERVAL_MAX))


def is_post_day(day: dt.date) -> bool:
    for d in post_days():
        if d >= day:
            return d == day


def upcoming(day: dt.date, count: int) -> list:
    out = []
    for d in post_days():
        if d >= day:
            out.append(d)
            if len(out) >= count:
                return out


def post(webhook_url: str, payload: dict) -> None:
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "kinjoukyou-fake-patch/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        if res.status not in (200, 204):
            raise RuntimeError(f"Discord returned HTTP {res.status}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="投稿せずに内容を表示")
    ap.add_argument("--date", help="YYYY-MM-DD（省略時は今日・JST）")
    ap.add_argument("--force", action="store_true", help="投稿日でなくても投稿する（手動テスト用）")
    ap.add_argument("--schedule", type=int, metavar="N", help="今日以降の投稿予定日をN件表示して終了")
    ap.add_argument("--test", action="store_true",
                    help="今すぐテスト投稿（毎回違う内容・タイトルに【テスト】が付く）")
    args = ap.parse_args()

    day = dt.date.fromisoformat(args.date) if args.date else dt.datetime.now(JST).date()

    if args.test:
        args.force = True
        if not args.date:
            # 何度試しても同じ文面にならないよう、内容だけランダムな日付で作る
            day = START_DATE + dt.timedelta(days=random.randint(0, 3650))

    if args.schedule:
        prev = None
        for d in upcoming(day, args.schedule):
            gap = f"（前回から{(d - prev).days}日）" if prev else ""
            print(f"{d:%Y/%m/%d} {gap}")
            prev = d
        return 0

    if not args.force and not args.dry_run and not is_post_day(day):
        nxt = upcoming(day, 1)[0]
        print(f"今日は投稿日ではありません（次回: {nxt:%Y/%m/%d}）")
        return 0

    payload = build_patch(day)
    if args.test:
        payload["embeds"][0]["title"] = "【テスト】" + payload["embeds"][0]["title"]

    if args.dry_run:
        e = payload["embeds"][0]
        print(e["title"], "\n", e["description"], "\n", e["footer"]["text"], sep="")
        return 0

    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        print("環境変数 DISCORD_WEBHOOK_URL を設定してください", file=sys.stderr)
        return 1
    post(url, payload)
    print("posted:", payload["embeds"][0]["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
