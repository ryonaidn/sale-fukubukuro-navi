#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
セール＆福袋ナビ 生成スクリプト
- 正本データ: お金ノート(jia-ji-bo) app.db の sales_items / fukubukuro_items を読み取り専用で読む
- 出力: index.html（データ埋め込み単一ファイル）, robots.txt, sitemap.xml
- 更新履歴は history.json（追記専用）を読み込んで表示する
再生成: python3 build_site.py
"""
import json
import sqlite3
import datetime
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = "/home/hatch/workspace/ts-spaces/jia-ji-bo/app.db"
SITE_URL = "https://ryonaidn.github.io/sale-fukubukuro-navi/"
VERSION = "v1.1"

# 分類リマップ（生成側のみ。正本DBには触らない）
# 「関西・大阪」は地域限定の分類なので廃止し、全国チェーンも関西ローカルも「実店舗チェーン」へ統合（2026-11-30 Ryo指示）
CATEGORY_REMAP = {
    "関西・大阪": "実店舗チェーン",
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


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>セール＆福袋ナビ｜全国のセール・キャンペーンと福袋2027を横断検索</title>
<meta name="description" content="Yahoo!ショッピング・楽天市場・Amazonや各企業のセール/キャンペーンと、福袋2027をまとめた非公式のまとめサイト。ジャンル別・季節イベント別に分類し、全件横断検索できます。締切が近い順に並び替え可能。">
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
@media (min-width:700px){.grid{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}}
</style>
</head>
<body>
<header>
<div class="wrap" style="padding-bottom:0">
<h1><span class="bag">🛍️</span> セール＆福袋ナビ</h1>
<p>全国のセール・キャンペーン（Yahoo!ショッピング／楽天市場／Amazon／各企業）と福袋2027をまとめた非公式サイトです。ジャンル別・季節イベント別に探せて、全件を横断検索できます。</p>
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

<div class="filterlabel">ジャンル</div>
<div class="chips" id="genreChips"></div>
<div class="filterlabel">季節・イベント</div>
<div class="chips season" id="seasonChips"></div>

<div class="sortrow">
<label for="sort">並び替え</label>
<select id="sort">
<option value="deadline">締切が近い順</option>
<option value="start">開始が近い順</option>
<option value="name">名前順</option>
</select>
<label><input type="checkbox" id="hideEnded" checked> 終了・完売を隠す</label>
</div>

<div id="list"></div>
<div id="noresult" class="empty" style="display:none">条件に合う項目がありませんでした。</div>

<section class="history">
<h2>📝 更新履歴</h2>
<ul id="historyList"></ul>
</section>

<a class="top-btn" href="#top" onclick="window.scrollTo({top:0,behavior:'smooth'});return false;">↑ トップへ</a>
</div>
<footer>
<p>※このサイトは個人が作成した非公式のまとめです。価格・日程などの情報は各項目の出典（公式ページ等）で必ずご確認ください。情報が古い場合や誤りがある場合があります。</p>
<p>バージョン __VERSION__</p>
</footer>

<script>
const DATA = __DATA_JSON__;
const today = new Date(); today.setHours(0,0,0,0);
let tab = 'sale', genre = '', season = '';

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
genres.map(g => '<button data-g="' + esc(g) + '" class="' + (genre===g?'active':'') + '">' + esc(g) + '</button>').join('');
gc.querySelectorAll('button').forEach(b => b.onclick = () => { genre = b.dataset.g; render();});
const seasons = [...new Set(items.flatMap(i => i.seasons))];
const order = ['ブラックフライデー','クリスマス','年末年始・初売り','ウインターセール','バレンタイン','節分','ひな祭り','ゴールデンウィーク','サマーセール・夏休み','お盆','ハロウィン','決算セール','スーパーSALE・お買い物マラソン','ポイント還元祭'];
seasons.sort((a,b) => order.indexOf(a) - order.indexOf(b));
const sc = document.getElementById('seasonChips');
sc.innerHTML = '<button data-s="" class="' + (season===''?'active':'') + '">すべて</button>' +
seasons.map(s => '<button data-s="' + esc(s) + '" class="' + (season===s?'active':'') + '">' + esc(s) + '</button>').join('');
sc.querySelectorAll('button').forEach(b => b.onclick = () => { season = b.dataset.s; render();});
}
function card(it){
const st = statusOf(it), dl = daysLeft(it);
let badges = '<span class="badge ' + st.cls + '">' + st.label + '</span>';
if(dl!== null && dl >= 0 && st.cls!== 'end') badges += '<span class="badge soon">あと' + dl + '日</span>';
if(isLottery(it)) badges += '<span class="badge lottery">抽選あり</span>';
badges += '<span class="badge genre">' + esc(it.genre) + '</span>';
(it.seasons || []).forEach(s => { badges += '<span class="badge season">' + esc(s) + '</span>';});
let priceLine = '';
if(it.type === 'fuku' && it.price) priceLine = '<div class="price">' + yen(it.price) + (it.value? ' <span style="font-size:.8rem;color:var(--muted)">（中身目安 ' + yen(it.value) + '）</span>': '') + '</div>';
const period = it.type === 'sale'
? (it.periodNote || [it.start, it.end].filter(Boolean).join(' 〜 '))
: [it.start, it.end].filter(Boolean).join(' 〜 ');
const detail = it.type === 'sale'? (it.contents || ''): ((it.method? '' + it.method + '\n': '') + (it.contents || ''));
const link = it.sourceUrl? '<div class="links">🔗 <a href="' + esc(it.sourceUrl) + '" target="_blank" rel="noopener">公式・出典ページを見る</a></div><div class="source">出典：' + esc(it.sourceName || it.sourceUrl) + '</div>': '';
const lastYear = it.lastYear? '<div class="source">昨年の様子：' + esc(it.lastYear) + '</div>': '';
return '<article class="card"><div class="badges">' + badges + '</div>' +
'<h3><span class="shop">' + esc(it.shop) + '</span> ' + esc(it.name) + '</h3>' +
priceLine +
(period? '<div class="meta">🗓 ' + esc(period) + '</div>': '') +
(detail? '<p class="body">' + esc(detail) + '</p>': '') +
link + lastYear + '</article>';
}
function render(){
buildChips();
const q = document.getElementById('q').value.trim().toLowerCase();
const sort = document.getElementById('sort').value;
const hideEnded = document.getElementById('hideEnded').checked;
let items = allItems().filter(it => {
if(genre && it.genre!== genre) return false;
if(season &&!(it.seasons || []).includes(season)) return false;
if(hideEnded){ const st = statusOf(it); if(st.label === '終了' || st.label === '完売') return false;}
if(q){
const hay = (it.name + ' ' + it.shop + ' ' + it.genre + ' ' + (it.contents || '') + ' ' + (it.method || '') + ' ' + (it.seasons || []).join(' ')).toLowerCase();
if(!hay.includes(q)) return false;
}
return true;
});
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
}
document.getElementById('tabs').querySelectorAll('button').forEach(b => {
b.onclick = () => {
tab = b.dataset.tab; genre = ''; season = '';
document.getElementById('tabs').querySelectorAll('button').forEach(x => x.classList.toggle('active', x === b));
render();
};
});
document.getElementById('q').addEventListener('input', render);
document.getElementById('sort').addEventListener('change', render);
document.getElementById('hideEnded').addEventListener('change', render);
document.getElementById('historyList').innerHTML = (DATA.history || []).map(h => '<li>' + esc(h.date) + ' ― ' + esc(h.text) + '</li>').join('');
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
