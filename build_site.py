#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
セール＆福袋ナビ 生成スクリプト
- 正本データ: お金ノート(jia-ji-bo) app.db の sales_items / fukubukuro_items を読み取り専用で読む
- 出力: index.html（データ埋め込み単一ファイル）, robots.txt, sitemap.xml
- 更新履歴は history.json（追記専用）を読み込んで表示する
- Pages版の追加要素（GA4）は pages_extras.json で制御する（測定IDが空の間はタグを出さない）
- Search Console の所有権確認ファイル（google*.html）には触らない（消さない・上書きしない）
再生成: python3 build_site.py
"""
import json
import re
import sqlite3
import datetime
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = "/home/hatch/workspace/ts-spaces/jia-ji-bo/app.db"
SITE_URL = "https://ryonaidn.github.io/sale-fukubukuro-navi/"
VERSION = "v1.6"

# 分類リマップ（生成側のみ。正本DBには触らない）
# 「関西・大阪」は地域限定の分類なので廃止し、全国チェーンも関西ローカルも「実店舗チェーン」へ統合（2026-11-30 Ryo指示）
CATEGORY_REMAP = {
    "関西・大阪": "実店舗チェーン",
}

# 地域タグ（生成側マッピングのみ。正本DBには触らない。2026-11-30 Ryo指示でジャンルとは別軸として追加）
# キーは正本DBの store（セール）／brand（福袋）の表記そのまま。載っていないものは「全国」。
# 全国チェーン・全国ECは「全国」。所在地・展開地域が特定できる地域特化の店だけ地域名を付ける（推測で付けない）。
REGIONS = ["全国", "北海道", "東北", "関東", "中部", "関西", "中国", "四国", "九州・沖縄"]

REGION_SALES = {
    "あべのハルカス近鉄本店": "関西",
    "イズミヤ／デイリーカナート／阪急オアシス": "関西",
    "スーパー玉出（大阪）": "関西",
    "ライフ（近畿店舗）": "関西",
    "万代（大阪・奈良・京都）": "関西",
    "京阪百貨店（守口・ひらかた等）": "関西",
    "大阪タカシマヤ（高島屋大阪店）": "関西",
    "阪急うめだ本店": "関西",
    "阪神梅田本店": "関西",
    "大丸心斎橋店・大丸梅田店ほか": "関西",
}

REGION_FUKU = {
    # 北海道
    "ロイズ（ROYCE'）": "北海道",
    "六花亭": "北海道",
    "柳月": "北海道",
    "石屋製菓（ISHIYA）": "北海道",
    "丸井今井・札幌三越": "北海道",
    "セイコーマート": "北海道",
    # 東北
    "ずんだ茶寮（菓匠三全）": "東北",
    # 関東
    "千疋屋総本店": "関東",
    "新宿高野": "関東",
    "松屋銀座": "関東",
    "松屋オンラインストア（松屋銀座）": "関東",
    "ルミネオンライン（アイルミネ）": "関東",
    "鴨川シーワールド": "関東",
    "浦和レッズ": "関東",
    "伊東屋": "関東",
    "東急百貨店": "関東",
    "東急百貨店ネットショッピング": "関東",
    "東武百貨店": "関東",
    "東武百貨店オンラインショッピング": "関東",
    "小田急百貨店": "関東",
    "小田急百貨店オンラインショッピング": "関東",
    "小田急百貨店（イッタラ）": "関東",
    "京王百貨店ネットショッピング": "関東",
    "ファンケル（高島屋日本橋・店頭予約）": "関東",
    # 中部
    "スガキヤ": "中部",
    "大和オンライン（香林坊大和・富山大和）": "中部",
    # 関西
    "なんばパークス": "関西",
    "グランフロント大阪": "関西",
    "ルクア大阪": "関西",
    "ららぽーと（門真・堺・EXPOCITY・和泉）": "関西",
    "コストコ（和泉・門真）": "関西",
    "関西スーパー": "関西",
    "コープこうべ／コープ": "関西",
    "阪急百貨店": "関西",
    "阪神百貨店": "関西",
    "阪急阪神百貨店": "関西",
    "京阪百貨店": "関西",
    "近鉄百貨店": "関西",
    "高島屋（大阪店・泉北店）": "関西",
    "大丸（心斎橋・梅田）／大丸松坂屋": "関西",
    "イズミヤ・阪急オアシス": "関西",
    "万代": "関西",
    "ひごペットフレンドリー": "関西",
    "オリックス・バファローズ": "関西",
    "阪神タイガース": "関西",
    "よーじや": "関西",
    "祇園辻利": "関西",
    "神戸風月堂": "関西",
    "ダイコクドラッグ": "関西",
    # 中国
    "天満屋ネットショップ": "中国",
    "福屋オンラインストア": "中国",
    # 九州・沖縄
    "サンエー（沖縄）": "九州・沖縄",
    "オリオンビール": "九州・沖縄",
    "味の明太子ふくや": "九州・沖縄",
    "石村萬盛堂": "九州・沖縄",
    "鶴屋百貨店オンライン（熊本）": "九州・沖縄",
}

# アダルト系の混入を防ぐ除外キーワード（Ryoルール：アダルト系福袋は専用チャット内のみ）
ADULT_KEYWORDS = ["アダルト", "成人向け", "18禁", "R-18"]

# 季節・イベントタグの判定ルール（名前・内容・備考のキーワード）
SEASON_RULES = [
    ("ブラックフライデー", ["ブラックフライデー", "BLACK FRIDAY", "Black Friday"]),
    ("クリスマス", ["クリスマス", "Christmas", "Xmas"]),
    ("年末年始・初売り", ["初売り", "年末", "歳末", "お年玉", "年始", "福袋"]),
    ("ウインターセール", ["ウインターセール", "ウィンターセール", "冬セール", "WINTER SALE"]),
    ("バレンタイン", ["バレンタイン", "Valentine"]),
    ("節分", ["節分"]),
    ("ひな祭り", ["ひな祭り", "雛祭り"]),
    ("ゴールデンウィーク", ["ゴールデンウィーク", "GWセール", "GWキャンペーン"]),
    ("サマーセール・夏休み", ["サマーセール", "夏セール", "夏休み", "SUMMER SALE", "夏の"]),
    ("お盆", ["お盆"]),
    ("ハロウィン", ["ハロウィン", "Halloween"]),
    ("決算セール", ["決算セール", "決算"]),
    ("スーパーSALE・お買い物マラソン", ["スーパーSALE", "お買い物マラソン", "大感謝祭", "超ポイントバック祭", "メガ割"]),
    ("ポイント還元祭", ["超PayPay祭", "ポイントアップ", "ポイント還元"]),
]


def season_tags(text):
    tags = []
    for label, kws in SEASON_RULES:
        for kw in kws:
            if kw in text:
                tags.append(label)
                break
    return tags


def is_adult(text):
    return any(kw in text for kw in ADULT_KEYWORDS)


# ---------------------------------------------------------------------------
# Pages版の追加要素（GA4）: pages_extras.json の設定で制御する。
# - ga4_measurement_id が空の間は、タグを一切出さない。
# - IDを設定すれば、再生成のたびに </head> 直前へ自動で入る（設定に1行書くだけ）。
# - 注入はマーカー判定つきで冪等（二重注入しない）。
# ---------------------------------------------------------------------------

PAGES_EXTRAS_PATH = os.path.join(HERE, "pages_extras.json")
GA4_MARKER = "pages-extra-ga4"


def load_pages_extras():
    if os.path.exists(PAGES_EXTRAS_PATH):
        with open(PAGES_EXTRAS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def apply_pages_extras(page):
    extras = load_pages_extras()
    ga4_id = str(extras.get("ga4_measurement_id") or "").strip()
    if not ga4_id:
        print("pages_extras: ga4_measurement_id が未設定のため GA4 タグは出しません")
        return page
    if not re.fullmatch(r"G-[A-Za-z0-9]+", ga4_id):
        print("pages_extras: ga4_measurement_id の形式が不正なため GA4 は無効です:", ga4_id)
        return page
    if GA4_MARKER in page:
        print("pages_extras: GA4 は既に含まれています（冪等）")
        return page
    snippet = (
        "<!-- " + GA4_MARKER + ": Google tag (gtag.js), injected by build_site.py -->\n"
        '<script async src="https://www.googletagmanager.com/gtag/js?id=' + ga4_id + '"></script>\n'
        "<script>\n"
        "window.dataLayer = window.dataLayer || [];\n"
        "function gtag(){dataLayer.push(arguments);}\n"
        "gtag('js', new Date());\n"
        "gtag('config', '" + ga4_id + "');\n"
        "</script>\n"
    )
    page = page.replace("</head>", snippet + "</head>", 1)
    print("pages_extras: GA4 タグを注入しました (id:", ga4_id + ")")
    return page


# ---------------------------------------------------------------------------
# 楽天アフィリエイト広告: pages_extras.json の rakuten_ad で制御する。
# - rakuten_ad.url が Ryo 本人のアフィリエイトリンク（hb.afl.rakuten.co.jp 等）の
#   ときだけ広告枠を出す。未設定なら枠は一切出さない（推測のIDは入れない）。
# - 広告には「PR｜広告」表記と rel="sponsored" を付ける（ステマ規制対応）。
# - 置き場所はテンプレート側のマーカー <!-- rakuten-ad-top --> / <!-- rakuten-ad-bottom -->。
# ---------------------------------------------------------------------------

RAKUTEN_AD_MARKERS = ("<!-- rakuten-ad-top -->", "<!-- rakuten-ad-bottom -->")


def apply_rakuten_ads(page):
    extras = load_pages_extras()
    ad = extras.get("rakuten_ad") or {}
    url = str(ad.get("url") or "").strip()
    text = str(ad.get("text") or "").strip() or "楽天市場でセール・福袋をチェック"
    valid = url.startswith("https://") and ("hb.afl.rakuten.co.jp" in url or "a.r10.to" in url)
    if not valid:
        if url:
            print("pages_extras: rakuten_ad.url が楽天アフィリエイトリンク形式でないため広告は出しません")
        else:
            print("pages_extras: rakuten_ad.url が未設定のため広告枠は出しません（枠の仕組みのみ用意）")
        for m in RAKUTEN_AD_MARKERS:
            page = page.replace(m, "")
        return page

    def esc_attr(s):
        return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")

    box = (
        '<aside class="adbox"><span class="adtag">PR｜広告</span>'
        '<a href="' + esc_attr(url) + '" target="_blank" rel="sponsored noopener">🛒 '
        + esc_attr(text) + "</a>"
        '<p class="adnote">※楽天市場へのアフィリエイトリンクです。リンク先の価格・在庫は楽天市場でご確認ください。</p></aside>'
    )
    for m in RAKUTEN_AD_MARKERS:
        page = page.replace(m, box)
    print("pages_extras: 楽天アフィリエイト広告を注入しました")
    return page


def main():
    con = sqlite3.connect("file:" + DB_PATH + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    sales = []
    for r in con.execute("SELECT * FROM sales_items ORDER BY COALESCE(end_date,'9999-12-31'), name"):
        text = " ".join(str(r[k] or "") for k in ("name", "store", "contents", "period_note", "official_note"))
        if is_adult(text):
            continue
        sales.append({
            "type": "sale",
            "name": r["name"],
            "shop": r["store"],
            "genre": CATEGORY_REMAP.get(r["category"], r["category"]),
            "region": REGION_SALES.get(r["store"], "全国"),
            "channel": r["channel"],
            "start": r["start_date"],
            "end": r["end_date"],
            "periodNote": r["period_note"] or "",
            "contents": r["contents"] or "",
            "announced": bool(r["announced"]),
            "officialNote": r["official_note"] or "",
            "sourceUrl": r["source_url"] or "",
            "sourceName": r["source_name"] or "",
            "lastYear": r["last_year_note"] or "",
            "seasons": season_tags(text),
        })

    fuku = []
    for r in con.execute("SELECT * FROM fukubukuro_items ORDER BY COALESCE(end_date,'9999-12-31'), brand"):
        text = " ".join(str(r[k] or "") for k in ("brand", "name", "genre", "contents", "sales_method"))
        if is_adult(text):
            continue
        seasons = season_tags(text)
        if "年末年始・初売り" not in seasons:
            seasons.append("年末年始・初売り")
        fuku.append({
            "type": "fuku",
            "name": r["name"],
            "shop": r["brand"],
            "genre": r["genre"],
            "region": REGION_FUKU.get(r["brand"], "全国"),
            "price": r["price_yen"],
            "priceNote": r["price_note"] or "",
            "value": r["value_yen"],
            "valueNote": r["value_note"] or "",
            "contents": r["contents"] or "",
            "method": r["sales_method"] or "",
            "start": r["start_date"],
            "end": r["end_date"],
            "status": r["status"] or "",
            "sourceUrl": r["source_url"] or "",
            "sourceName": r["source_name"] or "",
            "lastYear": r["last_year_note"] or "",
            "seasons": seasons,
        })
    con.close()

    # 生成側の追加データ（地域特化の店など。正本DBには入れない）
    extra_path = os.path.join(HERE, "extra_items.json")
    if os.path.exists(extra_path):
        with open(extra_path, encoding="utf-8") as f:
            for ex in json.load(f):
                text = " ".join(str(ex.get(k) or "") for k in ("name", "shop", "contents", "periodNote", "officialNote"))
                if is_adult(text):
                    continue
                ex = dict(ex)
                ex.setdefault("type", "sale")
                ex["seasons"] = season_tags(text)
                sales.append(ex)

    history_path = os.path.join(HERE, "history.json")
    history = []
    if os.path.exists(history_path):
        with open(history_path, encoding="utf-8") as f:
            history = json.load(f)

    data = {
        "sales": sales,
        "fuku": fuku,
        "history": history,
        "generatedAt": datetime.datetime.now().strftime("%Y-%m-%d"),
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    page = TEMPLATE.replace("__DATA_JSON__", data_json)
    page = page.replace("__SITE_URL__", SITE_URL)
    page = page.replace("__VERSION__", VERSION)
    page = page.replace("__COUNT_SALE__", str(len(sales)))
    page = page.replace("__COUNT_FUKU__", str(len(fuku)))
    page = apply_pages_extras(page)
    page = apply_rakuten_ads(page)
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)

    with open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\nSitemap: " + SITE_URL + "sitemap.xml\n")
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write("  <url><loc>" + SITE_URL + "</loc></url>\n</urlset>\n")

    print("sales=%d fuku=%d history=%d" % (len(sales), len(fuku), len(history)))
    print("index.html bytes:", os.path.getsize(os.path.join(HERE, "index.html")))

    # Search Console の所有権確認ファイル（google*.html）は消さない・触らない。
    # このスクリプトが書き出すのは index.html / robots.txt / sitemap.xml の3つだけ。
    for name in sorted(os.listdir(HERE)):
        if name.startswith("google") and name.endswith(".html"):
            print("search-console: 確認ファイルを保持しています:", name)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>セール＆福袋ナビ｜全国のセール・キャンペーンと福袋2027を横断検索</title>
<meta name="description" content="Yahoo!ショッピング・楽天市場・Amazonや各企業のセール/キャンペーンと、福袋2027をまとめた非公式のまとめサイト。ジャンル別・季節イベント別・地域別に分類し、全件横断検索できます。締切が近い順に並び替え可能。">
<meta property="og:title" content="セール＆福袋ナビ">
<meta property="og:description" content="全国のセール・キャンペーンと福袋2027を横断検索できるまとめサイト（非公式）">
<meta property="og:type" content="website">
<meta property="og:url" content="__SITE_URL__">
<style>
:root{
--red:#d92b2b; --orange:#f2760a; --gold:#f5a623; --cream:#fff8ec;
--ink:#2b2118; --muted:#7a6a58; --line:#f0ddc0; --card:#ffffff;
--green:#1d9e5f; --blue:#1c6dd9; --gray:#8a8a8a;
}
*{box-sizing:border-box}
body{margin:0;font-family:"Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif;background:var(--cream);color:var(--ink);line-height:1.55}
header{background:linear-gradient(135deg,#d92b2b,#f2760a);color:#fff;padding:22px 16px 16px}
header h1{margin:0;font-size:1.65rem;letter-spacing:.02em}
header h1.bag{font-size:1.5rem}
header p{margin:6px 0 0;font-size:.86rem;opacity:.95}
.wrap{max-width:960px;margin:0 auto;padding:0 12px 40px}
.searchbox{margin:14px 0 4px}
.searchbox input{width:100%;padding:13px 14px;font-size:1rem;border:2px solid var(--orange);border-radius:12px;background:#fff}
.count{font-size:.82rem;color:var(--muted);margin:6px 2px 0}
.tabs{display:flex;gap:8px;margin:14px 0 4px}
.tabs button{flex:1;padding:11px 4px;font-size:.98rem;font-weight:700;border:2px solid var(--orange);background:#fff;color:var(--orange);border-radius:12px;cursor:pointer}
.tabs button.active{background:var(--orange);color:#fff}
.tabs button.n{font-size:.78rem;font-weight:400}
.filterlabel{font-size:.8rem;font-weight:700;color:var(--muted);margin:12px 2px 4px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chips button{padding:6px 11px;font-size:.82rem;border:1.5px solid var(--line);background:#fff;border-radius:999px;cursor:pointer;color:var(--ink)}
.chips button.active{background:var(--red);border-color:var(--red);color:#fff}
.chips.season button.active{background:var(--blue);border-color:var(--blue)}
.chips.region button.active{background:var(--green);border-color:var(--green)}
.sortrow{display:flex;align-items:center;gap:8px;margin:14px 2px 8px;font-size:.85rem}
.sortrow select{padding:7px 9px;border:1.5px solid var(--line);border-radius:9px;background:#fff;font-size:.85rem}
.card{background:var(--card);border:1.5px solid var(--line);border-radius:14px;padding:13px 14px;margin:10px 0;box-shadow:0 1px 3px rgba(180,120,40,.08)}
.card h3{margin:4px 0 3px;font-size:1.02rem}
.card.shop{font-weight:700;color:var(--red)}
.card.meta{font-size:.84rem;color:var(--muted)}
.card.body{font-size:.88rem;margin:6px 0 0;white-space:pre-wrap}
.card.price{font-size:1.05rem;font-weight:800;color:var(--orange)}
.badges{display:flex;flex-wrap:wrap;gap:5px;margin:2px 0}
.badge{font-size:.72rem;font-weight:700;padding:2.5px 8px;border-radius:999px;color:#fff;background:var(--gray)}
.badge.genre{background:#fff;color:var(--muted);border:1.2px solid var(--line);font-weight:600}
.badge.season{background:#eaf2fd;color:var(--blue);border:1.2px solid #c4dbfa;font-weight:600}
.badge.region{background:#e6f4ec;color:var(--green);border:1.2px solid #bfe6cf;font-weight:700}
.badge.open{background:var(--green)}.badge.soon{background:var(--red)}
.badge.wait{background:var(--gold);color:#5c3d00}.badge.end{background:var(--gray)}
.badge.lottery{background:#8b46c7}
.links{margin-top:8px;font-size:.83rem}
.links a{color:var(--blue);word-break:break-all}
.source{font-size:.75rem;color:var(--muted);margin-top:5px}
.empty{padding:26px;text-align:center;color:var(--muted)}
section.history{background:#fff;border:1.5px solid var(--line);border-radius:14px;padding:14px 16px;margin:22px 0 0}
section.history h2{font-size:1rem;margin:0 0 8px}
section.history li{font-size:.84rem;margin:4px 0}
footer{max-width:960px;margin:0 auto;padding:0 12px 26px;font-size:.78rem;color:var(--muted)}
.top-btn{display:inline-block;margin-top:14px;padding:9px 16px;background:#fff;border:1.5px solid var(--line);border-radius:999px;color:var(--ink);text-decoration:none;font-size:.85rem}
.cal-sec{background:#fff;border:1.5px solid var(--line);border-radius:14px;padding:13px 14px;margin:16px 0 4px;box-shadow:0 1px 3px rgba(180,120,40,.08)}
.cal-sec h2{font-size:1rem;margin:0 0 8px}
.cal-head{display:flex;align-items:center;justify-content:space-between;margin:4px 0 8px}
.cal-title{font-weight:800;font-size:1.02rem}
.cal-navbtn{padding:6px 12px;font-size:.82rem;font-weight:700;border:1.5px solid var(--orange);background:#fff;color:var(--orange);border-radius:999px;cursor:pointer}
.cal-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
.cal-wd{text-align:center;font-size:.74rem;color:var(--muted);font-weight:700;padding:2px 0}
.cal-wd.sun{color:var(--red)}
.cal-wd.sat{color:var(--blue)}
.cal-cell{background:#fff;border:1.5px solid var(--line);border-radius:9px;min-height:66px;padding:3px;cursor:pointer;text-align:left;display:flex;flex-direction:column;gap:2px;font-family:inherit;color:var(--ink)}
.cal-cell.other{opacity:.35}
.cal-cell.today{border-color:var(--orange);box-shadow:inset 0 0 0 1.5px var(--orange)}
.cal-cell.sel{background:#fff1de;border-color:var(--red)}
.cal-dnum{font-size:.82rem;font-weight:700}
.cal-badge{font-size:.6rem;font-weight:700;color:#fff;border-radius:999px;padding:0 5px;line-height:1.55;white-space:nowrap;align-self:flex-start}
.cal-badge.start{background:var(--green)}
.cal-badge.end{background:var(--red)}
.cal-day{margin-top:10px;border-top:1.5px dashed var(--line);padding-top:10px}
.cal-day-title{font-size:.95rem;margin:0 0 6px}
.cal-hint{font-size:.84rem;color:var(--muted);margin:4px 0}
.cal-row{border:1.5px solid var(--line);border-radius:11px;padding:9px 11px;margin:8px 0;background:#fff}
.cal-row-name{font-size:.92rem;margin:3px 0 0}
.cal-row-name .shop{font-weight:700;color:var(--red)}
.cal-actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:7px}
.cal-role{font-size:.74rem;font-weight:800}
.cal-role.start{color:var(--green)}
.cal-role.end{color:var(--red)}
.cal-btn{font-size:.76rem;padding:5px 10px;border-radius:999px;border:1.5px solid var(--line);background:#fff;color:var(--ink);cursor:pointer;text-decoration:none;display:inline-block;font-family:inherit}
.cal-btn.gcal{border-color:#bcd2f7;color:var(--blue)}
.cal-mode{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 8px}
.cal-mode button{padding:5px 12px;font-size:.8rem;font-weight:700;border:1.5px solid var(--line);background:#fff;color:var(--ink);border-radius:999px;cursor:pointer;font-family:inherit}
.cal-mode button.active{background:var(--orange);border-color:var(--orange);color:#fff}
.cal-shop{display:block;font-size:.58rem;line-height:1.35;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
.cal-shop.start{color:var(--green)}
.cal-shop.end{color:var(--red)}
.cal-shop.more{color:var(--muted);font-weight:400}
.cal-note{font-size:.84rem;color:var(--muted);background:var(--cream);border:1.5px dashed var(--line);border-radius:9px;padding:8px 10px;margin-top:8px}
.cal-row-name .shop{font-size:1rem}
.cal-row-name .iname{display:block;font-size:.82rem;color:var(--muted);font-weight:400;margin-top:1px}
.card.flash{outline:3px solid var(--gold);outline-offset:2px}
.hero{display:flex;gap:16px;align-items:center}
.hero .herotext{flex:1;min-width:0}
.hero img.heroimg{width:108px;height:auto;flex:none}
.seasonbar{text-align:center;font-size:1.1rem;letter-spacing:.4em;padding:10px 0 0;opacity:.95}
.chips button img{width:19px;height:19px;object-fit:contain;vertical-align:-4px;margin-right:5px}
.card{display:flex;gap:12px}
.card .thumb{flex:none;width:66px;height:66px;background:#fff;border:1.5px solid var(--line);border-radius:12px;display:flex;align-items:center;justify-content:center;padding:5px}
.card .thumb img{max-width:100%;max-height:100%;object-fit:contain}
.card .cmain{flex:1;min-width:0}
.card .cmain h3{margin-top:2px}
.adbox{border:2px dashed var(--gold);background:#fffdf4;border-radius:14px;padding:12px 14px;margin:16px 0 4px;text-align:center}
.adbox .adtag{display:inline-block;font-size:.7rem;font-weight:800;color:#5c3d00;background:var(--gold);border-radius:999px;padding:2px 9px;margin-bottom:6px}
.adbox a{display:block;font-size:1rem;font-weight:800;color:var(--red);text-decoration:none}
.adbox a:hover{text-decoration:underline}
.adbox .adnote{font-size:.74rem;color:var(--muted);margin:6px 0 0}
@media (max-width:560px){.hero img.heroimg{width:78px}.card .thumb{width:54px;height:54px}}
@media (min-width:700px){.grid{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}}
</style>
</head>
<body>
<header>
<div class="wrap" style="padding-bottom:0">
<div class="hero">
<div class="herotext">
<h1><span class="bag">🛍️</span> セール＆福袋ナビ</h1>
<p>全国のセール・キャンペーン（Yahoo!ショッピング／楽天市場／Amazon／各企業）と福袋2027をまとめた非公式サイトです。ジャンル別・季節イベント別・地域別に探せて、全件を横断検索できます。</p>
</div>
<img class="heroimg" src="images/genre-fukubukuro.webp" alt="福袋を持った馬のイラスト">
</div>
<div class="seasonbar" id="seasonBar" aria-hidden="true"></div>
</div>
</header>
<div class="wrap">
<div class="searchbox">
<input id="q" type="search" placeholder="🔍 店名・ブランド・キャンペーン名で横断検索（例：楽天、ユニクロ、ブラックフライデー）">
<div class="count" id="count"></div>
</div>

<div class="tabs" id="tabs">
<button data-tab="sale" class="active">🏷️ セール・キャンペーン <span class="n">__COUNT_SALE__件</span></button>
<button data-tab="fuku">🎁 福袋2027 <span class="n">__COUNT_FUKU__件</span></button>
<button data-tab="all">すべて</button>
</div>

<!-- rakuten-ad-top -->

<div class="filterlabel">ジャンル</div>
<div class="chips" id="genreChips"></div>
<div class="filterlabel">季節・イベント</div>
<div class="chips season" id="seasonChips"></div>
<div class="filterlabel">地域</div>
<div class="chips region" id="regionChips"></div>

<div class="sortrow">
<label for="sort">並び替え</label>
<select id="sort">
<option value="deadline">締切が近い順</option>
<option value="start">開始が近い順</option>
<option value="name">名前順</option>
</select>
<label><input type="checkbox" id="hideEnded" checked> 終了・完売を隠す</label>
</div>

<section class="cal-sec">
<h2>🗓 カレンダー（開始・締切）</h2>
<div class="cal-mode" id="calMode">
<button type="button" data-m="all" class="active">すべて</button>
<button type="button" data-m="start">開始のみ</button>
<button type="button" data-m="end">締切のみ</button>
</div>
<div class="cal-head">
<button type="button" id="calPrev" class="cal-navbtn">◀ 前月</button>
<div class="cal-title" id="calTitle"></div>
<button type="button" id="calNext" class="cal-navbtn">次月 ▶</button>
</div>
<div id="calGrid"></div>
<div id="calNote"></div>
<div class="cal-day" id="calDay"></div>
</section>

<div id="list"></div>
<div id="noresult" class="empty" style="display:none">条件に合う項目がありませんでした。</div>

<!-- rakuten-ad-bottom -->

<section class="history">
<h2>📝 更新履歴</h2>
<ul id="historyList"></ul>
</section>

<a class="top-btn" href="#top" onclick="window.scrollTo({top:0,behavior:'smooth'});return false;">↑ トップへ</a>
</div>
<footer>
<p>※このサイトは個人が作成した非公式のまとめです。価格・日程などの情報は各項目の出典（公式ページ等）で必ずご確認ください。情報が古い場合や誤りがある場合があります。</p>
<p>ジャンルのイラストには「いらすとや」（https://www.irasutoya.com）の素材を利用しています。</p>
<p>バージョン __VERSION__</p>
</footer>

<script>
const DATA = __DATA_JSON__;
const GENRE_IMG = {
'ネット通販': 'images/genre-ec.webp',
'実店舗チェーン': 'images/genre-shop.webp',
'家電量販店': 'images/genre-kaden.svg',
'ポイント還元': 'images/genre-point.webp',
'外食': 'images/genre-gaisyoku.webp',
'食品・コンビニ': 'images/genre-conveni.webp',
'ファッション': 'images/genre-fashion.webp',
'カフェ': 'images/genre-cafe.webp',
'百貨店・モール': 'images/genre-dept.webp',
'コスメ・美容': 'images/genre-cosme.webp',
'雑貨・インテリア': 'images/genre-zakka.webp',
'日用品・雑貨': 'images/genre-zakka.webp',
'家電・デジモノ': 'images/genre-kaden.svg',
'スーパー・食品': 'images/genre-super.svg',
'スポーツ・アウトドア': 'images/genre-sports.webp',
'ゲーム・ホビー': 'images/genre-game.webp',
'書店・文具・メディア': 'images/genre-book.webp',
'その他': 'images/genre-fukubukuro.webp',
'ペット': 'images/genre-pet.webp',
'お酒': 'images/genre-sake.webp',
'ドラッグストア': 'images/genre-drug.webp'
};
function genreImg(g){ return GENRE_IMG[g] || ''; }
const today = new Date(); today.setHours(0,0,0,0);
let tab = 'sale', genre = '', season = '', region = '';

function dparse(s){ if(!s) return null; const p = s.split('-').map(Number); return new Date(p[0], p[1]-1, p[2]);}
function daysLeft(it){
const e = dparse(it.end); if(!e) return null;
return Math.round((e - today) / 86400000);
}
function statusOf(it){
const s = dparse(it.start), e = dparse(it.end), dl = daysLeft(it);
if(it.type === 'fuku' && it.status === '完売') return {cls:'end', label:'完売'};
if(it.type === 'fuku' && it.status === '未発表') return {cls:'wait', label:'未発表'};
if(it.type === 'sale' &&!it.announced) return {cls:'wait', label:'未発表（昨年実績）'};
if(e && e < today) return {cls:'end', label:'終了'};
if(s && s > today) return {cls:'wait', label:'開始待ち'};
if(dl!== null && dl <= 3) return {cls:'soon', label:'まもなく終了'};
return {cls:'open', label:'開催中・受付中'};
}
function isLottery(it){
const t = (it.method || '') + (it.contents || '');
return /抽選/.test(t);
}
function yen(n){ return n? '¥' + n.toLocaleString(): '';}
function esc(s){ const d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML;}

function allItems(){
if(tab === 'sale') return DATA.sales;
if(tab === 'fuku') return DATA.fuku;
return DATA.sales.concat(DATA.fuku);
}
function buildChips(){
const items = allItems();
const genres = [...new Set(items.map(i => i.genre))].sort();
const gc = document.getElementById('genreChips');
gc.innerHTML = '<button data-g="" class="' + (genre===''?'active':'') + '">すべて</button>' +
genres.map(g => { const im = genreImg(g); return '<button data-g="' + esc(g) + '" class="' + (genre===g?'active':'') + '">' + (im? '<img src="' + im + '" alt="" loading="lazy">': '') + esc(g) + '</button>'; }).join('');
gc.querySelectorAll('button').forEach(b => b.onclick = () => { genre = b.dataset.g; render();});
const seasons = [...new Set(items.flatMap(i => i.seasons))];
const order = ['ブラックフライデー','クリスマス','年末年始・初売り','ウインターセール','バレンタイン','節分','ひな祭り','ゴールデンウィーク','サマーセール・夏休み','お盆','ハロウィン','決算セール','スーパーSALE・お買い物マラソン','ポイント還元祭'];
seasons.sort((a,b) => order.indexOf(a) - order.indexOf(b));
const sc = document.getElementById('seasonChips');
sc.innerHTML = '<button data-s="" class="' + (season===''?'active':'') + '">すべて</button>' +
seasons.map(s => '<button data-s="' + esc(s) + '" class="' + (season===s?'active':'') + '">' + esc(s) + '</button>').join('');
sc.querySelectorAll('button').forEach(b => b.onclick = () => { season = b.dataset.s; render();});
const regionOrder = ['全国','北海道','東北','関東','中部','関西','中国','四国','九州・沖縄'];
const regions = [...new Set(items.map(i => i.region || '全国'))];
regions.sort((a,b) => regionOrder.indexOf(a) - regionOrder.indexOf(b));
const rc = document.getElementById('regionChips');
rc.innerHTML = '<button data-r="" class="' + (region===''?'active':'') + '">すべて</button>' +
regions.map(r => '<button data-r="' + esc(r) + '" class="' + (region===r?'active':'') + '">' + esc(r) + '</button>').join('');
rc.querySelectorAll('button').forEach(b => b.onclick = () => { region = b.dataset.r; render();});
}
function card(it){
const st = statusOf(it), dl = daysLeft(it);
let badges = '<span class="badge ' + st.cls + '">' + st.label + '</span>';
if(dl!== null && dl >= 0 && st.cls!== 'end') badges += '<span class="badge soon">あと' + dl + '日</span>';
if(isLottery(it)) badges += '<span class="badge lottery">抽選あり</span>';
badges += '<span class="badge genre">' + esc(it.genre) + '</span>';
if(it.region && it.region!== '全国') badges += '<span class="badge region">📍' + esc(it.region) + '</span>';
(it.seasons || []).forEach(s => { badges += '<span class="badge season">' + esc(s) + '</span>';});
let priceLine = '';
if(it.type === 'fuku' && it.price) priceLine = '<div class="price">' + yen(it.price) + (it.value? ' <span style="font-size:.8rem;color:var(--muted)">（中身目安 ' + yen(it.value) + '）</span>': '') + '</div>';
const period = it.type === 'sale'
? (it.periodNote || [it.start, it.end].filter(Boolean).join(' 〜 '))
: [it.start, it.end].filter(Boolean).join(' 〜 ');
const detail = it.type === 'sale'? (it.contents || ''): ((it.method? '' + it.method + '\n': '') + (it.contents || ''));
const link = it.sourceUrl? '<div class="links">🔗 <a href="' + esc(it.sourceUrl) + '" target="_blank" rel="noopener">公式・出典ページを見る</a></div><div class="source">出典：' + esc(it.sourceName || it.sourceUrl) + '</div>': '';
const lastYear = it.lastYear? '<div class="source">昨年の様子：' + esc(it.lastYear) + '</div>': '';
let calBtns = '';
if(isISODate(it.start)) calBtns += calBtnRow(it, 'start');
if(isISODate(it.end)) calBtns += calBtnRow(it, 'end');
const gim = genreImg(it.genre);
const thumb = gim? '<div class="thumb"><img src="' + gim + '" alt="' + esc(it.genre) + 'のイラスト" loading="lazy"></div>': '';
return '<article class="card" id="card-' + it._id + '">' + thumb + '<div class="cmain"><div class="badges">' + badges + '</div>' +
'<h3><span class="shop">' + esc(it.shop) + '</span> ' + esc(it.name) + '</h3>' +
priceLine +
(period? '<div class="meta">🗓 ' + esc(period) + '</div>': '') +
(detail? '<p class="body">' + esc(detail) + '</p>': '') +
link + lastYear + calBtns + '</div></article>';
}
function passesFilters(it){
const q = document.getElementById('q').value.trim().toLowerCase();
const hideEnded = document.getElementById('hideEnded').checked;
if(genre && it.genre!== genre) return false;
if(region && (it.region || '全国')!== region) return false;
if(season &&!(it.seasons || []).includes(season)) return false;
if(hideEnded){ const st = statusOf(it); if(st.label === '終了' || st.label === '完売') return false;}
if(q){
const hay = (it.name + ' ' + it.shop + ' ' + it.genre + ' ' + (it.region || '') + ' ' + (it.contents || '') + ' ' + (it.method || '') + ' ' + (it.seasons || []).join(' ')).toLowerCase();
if(!hay.includes(q)) return false;
}
return true;
}
function render(){
buildChips();
const sort = document.getElementById('sort').value;
let items = allItems().filter(passesFilters);
items.sort((a, b) => {
if(sort === 'deadline'){
const da = a.end || '9999-12-31', db = b.end || '9999-12-31';
return da < db? -1: da > db? 1: 0;
}
if(sort === 'start'){
const da = a.start || '9999-12-31', db = b.start || '9999-12-31';
return da < db? -1: da > db? 1: 0;
}
return a.name.localeCompare(b.name, 'ja');
});
document.getElementById('list').innerHTML = '<div class="grid">' + items.map(card).join('') + '</div>';
document.getElementById('noresult').style.display = items.length? 'none': 'block';
document.getElementById('count').textContent = '全' + allItems().length + '件中 ' + items.length + '件を表示（' + DATA.generatedAt + ' 時点のデータ）';
refreshCalendar();
}
document.getElementById('tabs').querySelectorAll('button').forEach(b => {
b.onclick = () => {
tab = b.dataset.tab; genre = ''; season = ''; region = '';
document.getElementById('tabs').querySelectorAll('button').forEach(x => x.classList.toggle('active', x === b));
render();
};
});
document.getElementById('q').addEventListener('input', render);
document.getElementById('sort').addEventListener('change', render);
document.getElementById('hideEnded').addEventListener('change', render);
// ---- カレンダー機能（開始・締切の月表示／外部カレンダー連携） ----
const NAVI_URL = '__SITE_URL__';
const NL = String.fromCharCode(10);
const CR = String.fromCharCode(13);
const BS = String.fromCharCode(92);
DATA.sales.forEach((it, i) => { it._id = 's' + i; });
DATA.fuku.forEach((it, i) => { it._id = 'f' + i; });
const ITEM_BY_ID = {};
DATA.sales.concat(DATA.fuku).forEach(it => { ITEM_BY_ID[it._id] = it; });
function isISODate(s){ return typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s); }
function dateKey(y, m, d){ return y + '-' + String(m + 1).padStart(2, '0') + '-' + String(d).padStart(2, '0'); }
function nextDayStr(s){ const d = dparse(s); d.setDate(d.getDate() + 1); return dateKey(d.getFullYear(), d.getMonth(), d.getDate()); }
function compactDate(s){ return s.split('-').join(''); }
function calTitleOf(it, role){ return (role === 'end' ? '【締切】' : '【開始】') + it.shop + ' ' + it.name; }
function calDescOf(it, role){
return (it.type === 'fuku' ? '福袋2027' : 'セール・キャンペーン') + '／' + it.genre +
(role === 'end' ? NL + '締切日です。' : NL + '開始日です。') + NL + 'セール＆福袋ナビ：' + NAVI_URL;
}
function gcalUrl(it, role){
const date = role === 'end' ? it.end : it.start;
return 'https://calendar.google.com/calendar/render?action=TEMPLATE&text=' + encodeURIComponent(calTitleOf(it, role)) +
'&dates=' + compactDate(date) + '/' + compactDate(nextDayStr(date)) +
'&details=' + encodeURIComponent(calDescOf(it, role));
}
function icsEscape(s){
return (s || '').split(BS).join(BS + BS).split(';').join(BS + ';').split(',').join(BS + ',').split(CR + NL).join(BS + 'n').split(NL).join(BS + 'n').split(CR).join(BS + 'n');
}
function icsStamp(){
const d = new Date(); const p = n => String(n).padStart(2, '0');
return d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds()) + 'Z';
}
function buildIcs(events){
const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//sale-fukubukuro-navi//JP', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH'];
events.forEach(ev => {
const it = ev.it, role = ev.role;
const date = role === 'end' ? it.end : it.start;
lines.push('BEGIN:VEVENT');
lines.push('UID:' + it._id + '-' + role + '-' + compactDate(date) + '@sale-fukubukuro-navi');
lines.push('DTSTAMP:' + icsStamp());
lines.push('DTSTART;VALUE=DATE:' + compactDate(date));
lines.push('DTEND;VALUE=DATE:' + compactDate(nextDayStr(date)));
lines.push('SUMMARY:' + icsEscape(calTitleOf(it, role)));
lines.push('DESCRIPTION:' + icsEscape(calDescOf(it, role)));
lines.push('END:VEVENT');
});
lines.push('END:VCALENDAR');
return lines.join(CR + NL);
}
function downloadIcs(events, fname){
const blob = new Blob([buildIcs(events)], {type: 'text/calendar;charset=utf-8'});
const url = URL.createObjectURL(blob);
const a = document.createElement('a');
a.href = url; a.download = fname;
document.body.appendChild(a); a.click();
setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 500);
}
function calBtnRow(it, role){
const date = role === 'end' ? it.end : it.start;
const d = dparse(date);
const label = (role === 'end' ? '締切 ' : '開始 ') + (d.getMonth() + 1) + '/' + d.getDate();
return '<div class="cal-actions"><span class="cal-role ' + role + '">' + label + '</span>' +
'<a class="cal-btn gcal" target="_blank" rel="noopener" href="' + esc(gcalUrl(it, role)) + '">📅 Googleカレンダーに追加</a>' +
'<button type="button" class="cal-btn" data-ics="' + it._id + '" data-role="' + role + '">⬇ .icsで保存</button></div>';
}
document.addEventListener('click', e => {
const b = e.target.closest ? e.target.closest('[data-ics]') : null;
if(!b) return;
const it = ITEM_BY_ID[b.dataset.ics];
if(it) downloadIcs([{it: it, role: b.dataset.role}], 'sale-navi-' + b.dataset.ics + '-' + b.dataset.role + '.ics');
});
let calMode = 'all';
let calEvents = {};
function rebuildCalEvents(){
const map = {};
allItems().forEach(it => {
if(!passesFilters(it)) return;
if(calMode !== 'end' && isISODate(it.start)){ (map[it.start] = map[it.start] || []).push({it: it, role: 'start'}); }
if(calMode !== 'start' && isISODate(it.end)){ (map[it.end] = map[it.end] || []).push({it: it, role: 'end'}); }
});
calEvents = map;
}
function refreshCalendar(){ renderCalendar(); renderCalDay(); }
function calShopLines(evs, role){
const seen = [];
evs.forEach(e => { if(!seen.includes(e.it.shop)) seen.push(e.it.shop); });
let h = '';
seen.slice(0, 2).forEach(s => { h += '<span class="cal-shop ' + role + '">' + esc(s) + '</span>'; });
if(seen.length > 2) h += '<span class="cal-shop more">+' + (seen.length - 2) + '件</span>';
return h;
}
let calY = 2026, calM = 11;
let calSel = null;
const WD = ['日', '月', '火', '水', '木', '金', '土'];
function renderCalendar(){
rebuildCalEvents();
document.getElementById('calTitle').textContent = calY + '年' + (calM + 1) + '月';
const startDay = new Date(calY, calM, 1).getDay();
const lastDate = new Date(calY, calM + 1, 0).getDate();
const prevLast = new Date(calY, calM, 0).getDate();
const todayKey = dateKey(today.getFullYear(), today.getMonth(), today.getDate());
let html = '<div class="cal-grid">';
WD.forEach((w, i) => { html += '<div class="cal-wd' + (i === 0 ? ' sun' : i === 6 ? ' sat' : '') + '">' + w + '</div>'; });
const totalCells = Math.ceil((startDay + lastDate) / 7) * 7;
let monthEvents = 0;
for(let i = 0; i < totalCells; i++){
const dayNum = i - startDay + 1;
let dObj, other = false;
if(dayNum < 1){ dObj = new Date(calY, calM - 1, prevLast + dayNum); other = true; }
else if(dayNum > lastDate){ dObj = new Date(calY, calM + 1, dayNum - lastDate); other = true; }
else dObj = new Date(calY, calM, dayNum);
const key = dateKey(dObj.getFullYear(), dObj.getMonth(), dObj.getDate());
const evs = calEvents[key] || [];
const starts = evs.filter(e => e.role === 'start');
const ends = evs.filter(e => e.role === 'end');
let badges = '';
if(starts.length) badges += calShopLines(starts, 'start') + '<span class="cal-badge start">開始' + starts.length + '</span>';
if(ends.length) badges += calShopLines(ends, 'end') + '<span class="cal-badge end">締切' + ends.length + '</span>';
if(!other) monthEvents += evs.length;
html += '<button type="button" class="cal-cell' + (other ? ' other' : '') + (key === todayKey ? ' today' : '') + (calSel === key ? ' sel' : '') + '" data-date="' + key + '"><span class="cal-dnum">' + dObj.getDate() + '</span>' + badges + '</button>';
}
html += '</div>';
document.getElementById('calGrid').innerHTML = html;
const note = document.getElementById('calNote');
if(monthEvents === 0){ note.innerHTML = '<div class="cal-note">この月には、現在の絞り込み条件に合う開始・締切がありません。条件を変えるか、別の月をご覧ください。</div>'; }
else note.innerHTML = '';
document.getElementById('calGrid').querySelectorAll('.cal-cell').forEach(b => b.onclick = () => { calSel = b.dataset.date; renderCalendar(); renderCalDay(); });
}
function renderCalDay(){
const box = document.getElementById('calDay');
if(!calSel){ box.innerHTML = '<p class="cal-hint">日付をタップすると、その日に開始・締切になる項目の一覧がここに表示されます。</p>'; return; }
const evs = calEvents[calSel] || [];
const d = dparse(calSel);
const head = (d.getMonth() + 1) + '月' + d.getDate() + '日（' + WD[d.getDay()] + '）';
if(!evs.length){ box.innerHTML = '<h3 class="cal-day-title">' + head + '</h3><p class="cal-hint">現在の絞り込み条件では、この日に開始・締切の項目はありません。</p>'; return; }
const byItem = {};
evs.forEach(e => { const g = byItem[e.it._id] || (byItem[e.it._id] = {it: e.it, roles: []}); if(!g.roles.includes(e.role)) g.roles.push(e.role); });
const groups = Object.values(byItem);
groups.sort((a, b) => (a.roles.includes('end') ? 0 : 1) - (b.roles.includes('end') ? 0 : 1));
let html = '<h3 class="cal-day-title">' + head + ' の開始・締切（' + groups.length + '件）</h3>';
html += '<div class="cal-actions"><button type="button" class="cal-btn" id="calDayIcs">⬇ この日の全項目を .ics で保存（Appleカレンダー等）</button></div>';
groups.forEach(g => {
const it = g.it;
let badges = '';
if(g.roles.includes('end')) badges += '<span class="badge soon">締切</span>';
if(g.roles.includes('start')) badges += '<span class="badge open">開始</span>';
badges += '<span class="badge">' + (it.type === 'fuku' ? '🎁 福袋' : '🏷️ セール') + '</span>';
badges += '<span class="badge genre">' + esc(it.genre) + '</span>';
let btns = '<div class="cal-actions"><button type="button" class="cal-btn" data-goto="' + it._id + '">カードを見る</button></div>';
if(g.roles.includes('start')) btns += calBtnRow(it, 'start');
if(g.roles.includes('end')) btns += calBtnRow(it, 'end');
html += '<div class="cal-row"><div class="badges">' + badges + '</div><div class="cal-row-name"><span class="shop">' + esc(it.shop) + '</span><span class="iname">' + esc(it.name) + '</span></div>' + btns + '</div>';
});
box.innerHTML = html;
box.querySelectorAll('[data-goto]').forEach(b => b.onclick = () => { const it = ITEM_BY_ID[b.dataset.goto]; if(it) gotoCard(it); });
const bulk = document.getElementById('calDayIcs');
if(bulk) bulk.onclick = () => downloadIcs(evs, 'sale-navi-' + calSel + '.ics');
}
function gotoCard(it){
tab = 'all'; genre = ''; season = ''; region = '';
document.getElementById('q').value = '';
document.getElementById('hideEnded').checked = false;
document.getElementById('tabs').querySelectorAll('button').forEach(x => x.classList.toggle('active', x.dataset.tab === 'all'));
render();
const el = document.getElementById('card-' + it._id);
if(el){ el.scrollIntoView({behavior: 'smooth', block: 'start'}); el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1800); }
}
document.getElementById('calPrev').onclick = () => { calM--; if(calM < 0){ calM = 11; calY--; } renderCalendar(); };
document.getElementById('calNext').onclick = () => { calM++; if(calM > 11){ calM = 0; calY++; } renderCalendar(); };
document.getElementById('calMode').querySelectorAll('button').forEach(b => b.onclick = () => {
calMode = b.dataset.m;
document.getElementById('calMode').querySelectorAll('button').forEach(x => x.classList.toggle('active', x === b));
renderCalendar(); renderCalDay();
});
renderCalendar();
renderCalDay();
document.getElementById('historyList').innerHTML = (DATA.history || []).map(h => '<li>' + esc(h.date) + ' ― ' + esc(h.text) + '</li>').join('');
// 季節の飾り（月ごとに切り替え）
(function(){
const SEASONS = ['🎍✨🧧','👹💝🍫','🌸🎎🌷','🌸🌷🐝','🎏🌿🍀','☔🐸💧','🎋🌌⭐','🌻🍉🌊','🎑🍡🐇','🎃👻🍬','🍁🦔🌰','🎄⛄🎅'];
const bar = document.getElementById('seasonBar');
if(bar) bar.textContent = SEASONS[today.getMonth()];
})();
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
