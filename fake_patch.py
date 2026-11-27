#!/usr/bin/env python3
"""
東方錦上京 〜 Fossilized Wonders. の「嘘パッチノート」を生成して
Discord の Webhook に投稿するスクリプト。

・外部ライブラリ不要（Python 3.8+ 標準ライブラリのみ）
・日付をシードにしているので、同じ日に何度実行しても同じ内容になる
・cron / GitHub Actions などで1日1回実行する想定

使い方:
  python fake_patch.py --dry-run          # 投稿せずに標準出力へ
  python fake_patch.py --dry-run --test   # 毎回違う内容で試す
  python fake_patch.py --cvss-check       # 脆弱性ネタごとのCVSSスコア一覧
  DISCORD_WEBHOOK_URL=... python fake_patch.py
"""

import argparse
import datetime as dt
import json
import math
import os
import random
import re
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

NEW＿PLAYERS = ["十六夜咲夜","魂魄妖夢","鈴仙・優曇華院・イナバ","東風谷早苗","摩多羅隠岐奈","射命丸文","チルノ","九十九弁々","宇佐見菫子","渡里ニナ","魅魔","玄爺","前鬼と後鬼","蟒蛇","魔理沙に化けた狸","嫦娥","マルチバースの岩傘","ヤマネ","邪龍","三妖精ハウスを単身で占領したツチノコ","火焔猫燐","物部布都","寅丸星","クラウンピース","レジギガス","ホフゴブリン","チュパカブラ","スティーブ・ロジャース","太田順也"]

# COMMENT = ["ただ怒りに燃える","地獄からの使者","超能力女子高生","射命丸文",]

STONES = [
    "スカーレットデビル", "クリーチャーレッド", "イエローサブタレニアン",
    "インペリシャブルムーン", "ビーストハードネス", "シントイズムウィンド",
    "ブルーシーズン", "コモン魔石",
]

BOSSES = ["ユイマン・浅間", "道神馴子", "塵塚ウバメ", "綿月豊姫", "磐永阿梨夜", "渡里ニナ", "封獣チミ"]

STAGES = ["Stage1", "Stage2", "Stage3", "Stage4", "Stage5", "Stage6", "Extra"]

DIFFS = ["Easy", "Normal", "Hard", "Lunatic"]

THINGS = [
    "異変敵ゲージ", "異変石の欠片", "ボムの欠片", "残機の欠片", "グレイズ判定",
    "当たり判定", "陰陽玉", "小ピラミッド型の敵", "菱形の石", "緑クナイ弾",
    "米弾", "へにょりレーザー", "異変攻撃", "スペルプラクティス", "リプレイ保存",
    "タイトル画面のBGM", "ポーズメニュー", "エンディングのスタッフロール",
    "マスタースパーク", "夢想封印", "妖精", "幽霊", "Pアイテム", "ZUN",
    "結晶弾", "炎弾", "賽銭箱", "おまけ.txt", "スコアファイル", "コンティニュー画面",
    "会話シーンの立ち絵", "ミュージックルーム", "キーコンフィグ", "点アイテム",
]

# {RAND} と書くと 0〜1000 の数字に置き換わる（どのリストの中でも使える）
FUNNY_VALUES = [
    "{RAND}倍", "0.7倍", "ちょうど1.0001倍", "πフレーム", "本人の気分次第",
    "今月の2軒目ラジオでZUNが飲んだビールの量に比例", "月齢に連動", "プレイヤーの年収に比例",
    "前日の湿度×{RAND}", "8フレーム（固定、ただし長く感じる）",
    "霊夢のその日の勘で決定", "賽銭箱の中身と同じ数", "円周率の{RAND}桁目",
    "前作と同じ（ただし体感は別）", "例大祭までの残り日数", "√2倍（四捨五入しない）",
]

# ── 各カテゴリのテンプレ。{p}=自機 {s}/{s2}=異変石 {b}/{b2}=ボス {st}=ステージ
#    {d}/{d2}=難易度 {t}=何か {v}=変な値 {n}=数字(2〜99) {n2}=数字(1〜9)
#    {unit}=単位 {fake_stone}=架空の異変石 {RAND}=0〜1000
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
    "異変敵ゲージの溜まる速度を{v}にしました。",
    "{b}の体力を{n}%増やしました。その分、会話シーンで弱音を吐くようになります。",
    "{st}の中ボスの登場タイミングを{n2}フレーム早めました。誰も気づかないと思います。",
    "異変石「{s}」の性能を下方修正しました。強すぎるという意見が{RAND}件寄せられたためです。",
    "異変石「{s}」の性能を上方修正しました。誰も使っていなかったためです。",
    "{p}のショットの見た目を{n}%派手にしました。威力は変わりません。",
    "{d}の残機の初期数を{n2}に変更しました。{d2}は変わりません。",
    "{t}の当たり判定を{v}にしました。見た目はそのままです。",
    "{b}が{st}以外にも出張してくる確率を{n}%から{n2}%に下げました。",
    "残機の欠片が{n2}個で1機になるようにしました。今までは何個だったか思い出せません。",
    "{p}のグレイズ時の効果音を{n}%大きくしました。快感も{n}%増えます。",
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
    "{b}と{b2}の立ち絵が会話中に入れ替わる不具合を修正しました。本人たちは気に入っていたようです。",
    "{st}クリア後、{p}がしばらく画面の端から動かなくなる不具合を修正しました。",
    "おまけ.txtの{n}行目に誤字がありました。直したら別の行に誤字が出ました。",
    "ミュージックルームで{st}のBGMを{RAND}回連続で再生すると、曲名が変わる不具合を修正しました。",
    "コンティニュー画面で{n2}秒待つと、{b}が先に帰ってしまう不具合を修正しました。",
    "{t}が{t2}と同じ色で表示され、見分けがつかない問題を修正しました。",
    "Escキーを{n}回連打すると、タイトル画面に{b}が座り込む不具合を修正しました。",
    "{d}で{p}を選ぶと、エンディングが{n2}秒だけ別の作品になる不具合を修正しました。",
    "異変敵が画面上部に逃げたあと、{n}秒後に照れながら戻ってくる不具合を修正しました。",
    "スコアが{RAND}万点を超えると、桁が1つ増えて見える問題を修正しました（増えてはいません）。",
    "{s}の説明文に「たぶん」が{n2}回含まれていた問題を修正しました。",
    "新たに自機として{np}を追加しました。"
]

NEW = [
    "新難易度「{d}+」を追加しました。{d}と何が違うのかは開発者にも分かりません。",
    "異変石「{s}」の新しいフレーバーテキストを追加しました。より意味深になっています。",
    "{st}クリア時、{b}が感想をひとこと言うようになりました。",
    "オプション画面に「{t}を拝む」ボタンを追加しました。効果はありません。",
    "{p}が{n}回連続で被弾すると、{b}が少し手加減してくれるようになりました（{d}のみ）。",
    "実績「{t}を{n}{unit}集めた」を追加しました。",
    "新しい異変石「{fake_stone}」を追加しました。モチーフ作品は不明です。",
    "{b}をプレイヤーキャラとして使えるようにしました（ただし{st}のみ、かつ当たり判定が{v}）。",
    "ポーズメニューに「{b}に謝る」を追加しました。",
    "タイトル画面を{RAND}時間放置すると、{b}と{b2}がしりとりを始めるようになりました。",
    "リプレイに{p}の心の声の字幕を付けられるようにしました。",
    "新モード「{t}だけで戦うモード」を追加しました。",
    "異変石を{n2}個同時に装備できるようにしました。画面が見えなくなります。",
    "ミュージックルームに{b}のテーマ曲（{n2}倍速版）を追加しました。",
    "エンディング後に{b}のおまけ会話を追加しました。本編より長いです。",
    "{st}に隠しルートを追加しました。入口は{t}の裏です。",
    "異変石の合成機能を追加しました。結果は毎回「{s}」になります。",
]

KNOWN = [
    "{st}で{t}が多すぎて処理落ちする場合があります。仕様です。",
    "{b}が強すぎるという報告をいただいていますが、強いのは仕様です。",
    "{p}が{t}に話しかけても返事がありません。",
    "異変石「{s}」の効果が説明文と微妙に違う気がする件は、現在調査中です（調査担当: {b}）。",
    "{d}が{d2}より簡単に感じる場合がありますが、気のせいです。",
    "{b}が{st}で既に{p}を待っている場合があります。早めに向かってください。",
    "{t}の動きが前作に似ているという指摘がありますが、たぶん偶然です。",
    "一部の環境で{t}が{n2}フレームだけ透明になります。神隠しの可能性があります。",
    "今回のパッチで{b}の台詞が{n}文字長くなりました。読み飛ばしは非推奨です。",
    "パッチ適用後、異変石の欠片の数が{n}個ずれて見える場合があります。数え直してください。",
]

# ── 脆弱性ネタ ──
# 各ネタに CVSS v3.1 の基本評価基準を付けている。スコアはここから本物の計算式で出す。
#   AV 攻撃元区分   N=ネットワーク A=隣接 L=ローカル P=物理
#   AC 攻撃条件     L=低 H=高
#   PR 必要な特権   N=不要 L=低 H=高
#   UI 利用者の関与 N=不要 R=要
#   S  スコープ     U=変更なし C=変更あり（被害が作品・結界の外まで及ぶ）
#   C/I/A 機密性・完全性・可用性への影響  N=なし L=低 H=高
VULN = [
    ("{st}で{t}を{n}回グレイズすると、異変石の欠片を無限に生成できる問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:N"),
    ("異変石「{s}」の異変攻撃中に{p}の当たり判定が一時的に消失する問題を修正しました。",
     "AV:L/AC:H/PR:N/UI:N/S:U/C:N/I:H/A:N"),
    ("{b}のスペルカード名に細工した文字列を入れると、{b2}の弾幕を実行できる問題を修正しました。",
     "AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:H/A:H"),
    ("改ざんしたリプレイファイルを再生すると、再生した人の{p}の残機が{n}億機になる問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:R/S:U/C:N/I:H/A:N"),
    ("聖域の結界を{t}経由で外側から開けられる問題を修正しました。",
     "AV:N/AC:H/PR:N/UI:N/S:C/C:H/I:H/A:H"),
    ("異変敵ゲージがオーバーフローして負の値になり、異変敵が{n}体同時に湧いてゲームが止まる問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"),
    ("ポーズ中に{t}を連打すると、{d}のスコアを{d2}の欄に書き換えられる問題を修正しました。",
     "AV:L/AC:H/PR:N/UI:N/S:U/C:N/I:L/A:N"),
    ("{b}が{p}の賽銭箱の中身にアクセスできてしまう権限昇格の問題を修正しました。",
     "AV:A/AC:L/PR:L/UI:N/S:C/C:H/I:N/A:N"),
    ("異変石「{s}」と「{s2}」を同時に装備すると、隣の作品のセーブデータを読めてしまう問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:C/C:H/I:N/A:N"),
    ("{st}のBGMを逆再生すると任意のスペルカードが宣言される問題を修正しました（再生機器の前にいる必要あり）。",
     "AV:P/AC:H/PR:N/UI:R/S:U/C:N/I:L/A:L"),
    ("管理者用パスワードの初期値が「ZUN」のままだった問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    ("陰陽玉に任意のコードを書き込み、拾った人の環境で実行できる問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H"),
    ("霧雨魔理沙が他のプレイヤーのアイテムを「借りて」いける問題を修正しました。返却はされません。",
     "AV:A/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N"),
    ("{b}のBGMの音量の変化から、次のスペルカードを推測できるサイドチャネルの問題を修正しました。",
     "AV:L/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N"),
    ("ボムの欠片を同時に{n2}箇所で拾うと二重に加算される競合状態の問題を修正しました。",
     "AV:L/AC:H/PR:N/UI:N/S:U/C:N/I:L/A:N"),
    ("スコアファイルの暗号化がROT13だった問題を修正しました。今後はROT26を使います。",
     "AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N"),
    ("デバッグ用の「ZUN無敵モード」が製品版に残っていた問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:N"),
    ("妖精がプレイヤーのキー入力をこっそり記録していた問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"),
    ("異変石の欠片をマイナス{n}個拾えるアンダーフローの問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:L"),
    ("{b}の弾幕が結界を越えて、外の世界のプレイヤーの画面にまで表示される問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:N/S:C/C:N/I:N/A:H"),
    ("ゲームをクリアしていなくても、URLを直接入力するとエンディングを見られる認証回避の問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N"),
    ("セーブデータのチェックサムがビールの銘柄名だった問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:N"),
    ("{st}のステージ背景に、開発中の{b2}の未公開スペルカードが写り込んでいた問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N"),
    ("{p}の名前を{RAND}文字にするとバッファオーバーフローが起き、{b}が操作できるようになる問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    ("賽銭箱への入金額が検証されず、マイナスの額を投げるとお賽銭が増える問題を修正しました。",
     "AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:H/A:N"),
    ("異変石「{s}」のフレーバーテキストを読むと、読んだ人が{n2}秒間異変を起こしたくなる問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:R/S:C/C:N/I:L/A:N"),
    ("{b}がログを残さずに弾を撃てる問題を修正しました。今後は撃った弾がすべて文々。新聞に記録されます。",
     "AV:L/AC:L/PR:H/UI:N/S:U/C:N/I:L/A:N"),
    ("スペルプラクティスから本編のボスを呼び出し、{p}を{n}回連続で撃墜させられる問題を修正しました。",
     "AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"),
    ("ネットワーク越しに{b}の会話シーンを無限にループさせられる問題を修正しました。",
     "AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"),
    ("聖域の鍵が{t}の下に置かれていた問題を修正しました。今後は{t2}の下に置きます。",
     "AV:P/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:N"),
]

# ネタ用の読み替え（ベクトルの意味を幻想郷風に表示する）
CVSS_JOKE = {
    "AV": {"N": "外の世界", "A": "幻想郷", "L": "博麗神社", "P": "聖域"},
    "AC": {"L": "Easy", "H": "Lunatic"},
    "PR": {"N": "なし", "L": "妖精", "H": "神"},
    "UI": {"N": "なし", "R": "お賽銭"},
    "S": {"U": "結界内", "C": "結界越え"},
}

FAKE_STONE_A = ["サイバー", "ノスタルジック", "メディスン", "ハイパー", "ネオ", "ロスト", "ミッドナイト", "ルナ", "サニー", "スター", "チルノ", "大", "リリー", "クラウン", "エタニティ", "摩多羅", "残りは少ないよ", "ASいじっぱり", "エターナル", "シークレット", "キング", "メタリック", "エステティック", "{RAND}回目の", "アンダー", "スカーレット", "フォー", "インペリシャブル", "シントイズム", "クリーチャー", "ウルトラ", "スノー", "ブルー", "イエロー", "ビースト", "アベンジャーズ", "オメガ", "アルファ", "ビブラニウム", "Ζ", "インフィニティ", "マインド", "タイム", "パワー", "リアリティ", "スペース", "ソウル", "デビル", "アンディファインド", "デザイア"]
FAKE_STONE_B = ["ラクーン", "テンプラ", "サンセット", "バンブー", "ゴースト", "サケ", "メランコリー", "チャイルド", "ホワイト", "便", "チルノ", "ミルク", "サファイア", "妖精", "ピース", "ラルバ", "順也", "ガンダム", "ギドラ", "ストーン", "残りは少ないよ", "あなたの寿命", "13", "{RAND}", "ノーレッジ", "エメラルド", "クリスタル", "ムーン", "サン", "ポーラースター", "ポラリス", "エンドゲーム", "ルビー", "アベンジャーズ", "レッド", "ドゥームズデイ", "ビブラニウム", "アダマンチウム", "ヒヒイロカネ", "ΖΖ", "ストーン", "デビル", "マン", "ブロッサム", "シーズン", "サブタレイニアン", "ハードネス", "ウィンド", "オブジェクト"]
UNITS = ["個", "枚", "回", "フレーム", "ドット"]

TAGLINES = [
    "今回もZUNはビールを片手に修正しました。",
    "このパッチで幻想郷のバランスがより一層保たれます。",
    "前回のパッチで発生した不具合は、今回のパッチで別の不具合に置き換わりました。",
    "なお、このパッチは聖域の許可を得ています。",
    "パッチの適用には異変石の欠片が{n}個必要です。",
    "文々。新聞の一面にも載る予定です。",
    "パッチノートの内容は{b}が監修しました。",
    "適用後は博麗神社にお参りしてから起動してください。",
    "このパッチは{RAND}回のテストプレイを経ていません。",
    "次回のパッチは{b}の機嫌次第です。",
    "パッチのサイズは{n}KBですが、心の重さは測れません。",
]

# ─────────────────────── 生成ロジック ───────────────────────

RAND_RE = re.compile(r"\{RAND\}")


def fill(tpl: str, rng: random.Random) -> str:
    d1, d2 = rng.sample(DIFFS, 2)
    s1, s2 = rng.sample(STONES, 2)
    b1, b2 = rng.sample(BOSSES, 2)
    t1, t2 = rng.sample(THINGS, 2)
    text = tpl.format(
        p=rng.choice(PLAYERS),
        np=rng.choice(NEW_PLAYERS),
        s=s1, s2=s2,
        b=b1, b2=b2,
        st=rng.choice(STAGES),
        d=d1, d2=d2,
        t=t1, t2=t2,
        v=rng.choice(FUNNY_VALUES),
        n=rng.randint(2, 99),
        n2=rng.randint(1, 9),
        unit=rng.choice(UNITS),
        fake_stone=rng.choice(FAKE_STONE_A) + rng.choice(FAKE_STONE_B),
        fake_stone2=rng.choice(FAKE_STONE_A) + rng.choice(FAKE_STONE_B),
        RAND="{RAND}",  # 下でまとめて置き換える
    )
    # 差し込んだ値（変な値・架空の異変石名など）の中の {RAND} も、1つずつ別の数字にする。
    # rng を使うので、同じ日なら同じ数字になる。
    return RAND_RE.sub(lambda _: str(rng.randint(0, 1000)), text)


def version_for(day: dt.date) -> str:
    days = max((day - RELEASE_DATE).days, 0)
    minor = days // 26
    letter = chr(ord("a") + days % 26)
    return f"ver 1.{minor:02d}{letter}"


# ── CVSS v3.1 基本値の計算（FIRST の仕様書どおり） ──
CVSS_W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "CIA": {"H": 0.56, "L": 0.22, "N": 0.0},
}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    if i % 10000 == 0:
        return i / 100000.0
    return (math.floor(i / 10000) + 1) / 10.0


def parse_vector(vec: str) -> dict:
    return dict(part.split(":") for part in vec.split("/"))


def cvss_score(vec: str) -> float:
    m = parse_vector(vec)
    changed = m["S"] == "C"
    pr = {"N": 0.85, "L": 0.68 if changed else 0.62, "H": 0.5 if changed else 0.27}[m["PR"]]
    iss = 1 - (1 - CVSS_W["CIA"][m["C"]]) * (1 - CVSS_W["CIA"][m["I"]]) * (1 - CVSS_W["CIA"][m["A"]])
    if changed:
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    else:
        impact = 6.42 * iss
    expl = 8.22 * CVSS_W["AV"][m["AV"]] * CVSS_W["AC"][m["AC"]] * pr * CVSS_W["UI"][m["UI"]]
    if impact <= 0:
        return 0.0
    if changed:
        return _roundup(min(1.08 * (impact + expl), 10))
    return _roundup(min(impact + expl, 10))


def severity(score: float) -> str:
    # CVSS v3 の深刻度区分
    if score == 0:
        return "なし"
    if score < 4.0:
        return "Low"
    if score < 7.0:
        return "Medium"
    if score < 9.0:
        return "High"
    return "Critical"


def joke_vector(vec: str) -> str:
    m = parse_vector(vec)
    return (f"攻撃元:{CVSS_JOKE['AV'][m['AV']]} / 難度:{CVSS_JOKE['AC'][m['AC']]} / "
            f"権限:{CVSS_JOKE['PR'][m['PR']]} / 関与:{CVSS_JOKE['UI'][m['UI']]} / "
            f"{CVSS_JOKE['S'][m['S']]}")


def vuln_lines(day: dt.date, rng: random.Random) -> list:
    """脆弱性修正セクション。CVE番号と、内容から計算したCVSSスコア付き。"""
    lines = ["**🔒 脆弱性の修正**"]
    picked = rng.sample(VULN, rng.randint(1, 3))
    picked.sort(key=lambda v: -cvss_score(v[1]))  # 深刻なものから並べる
    for i, (tpl, vec) in enumerate(picked):
        # 実在のCVEと番号が被らないよう「GENSOKYO」を挟んだ架空形式にしている
        cve = f"CVE-GENSOKYO-{day.year}-{day:%m%d}{i + 1}"
        score = cvss_score(vec)
        lines.append(f"・`{cve}` — CVSS **{score:.1f}**（{severity(score)}）")
        lines.append(f"　{fill(tpl, rng)}")
        lines.append(f"　`CVSS:3.1/{vec}`")
        lines.append(f"　（{joke_vector(vec)}）")
    lines.append("")
    return lines


def build_patch(day: dt.date) -> dict:
    rng = random.Random(day.isoformat())
    sections = [
        ("⚖️ バランス調整", BALANCE, rng.randint(2, 4)),
        ("🐛 不具合修正", BUGFIX, rng.randint(2, 5)),
        ("✨ 新要素", NEW, rng.randint(1, 3)),
        ("⚠️ 既知の問題", KNOWN, rng.randint(1, 2)),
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
            "description": "\n".join(lines)[:4096],  # Discord の上限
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
    ap.add_argument("--cvss-check", action="store_true", help="脆弱性ネタごとのCVSSスコア一覧を表示して終了")
    args = ap.parse_args()

    if args.cvss_check:
        for tpl, vec in sorted(VULN, key=lambda v: -cvss_score(v[1])):
            s = cvss_score(vec)
            print(f"{s:4.1f} {severity(s):8} {vec}  {tpl[:40]}")
        return 0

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
