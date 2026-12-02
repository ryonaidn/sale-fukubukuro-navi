# セール＆福袋ナビ

全国のセール・キャンペーン（Yahoo!ショッピング／楽天市場／Amazon／各企業）と福袋2027をまとめた、個人作成の非公式まとめサイトです。

- 公開URL: https://ryonaidn.github.io/sale-fukubukuro-navi/
- 機能: ジャンル別分類、季節・イベント別タグ、全件横断検索、締切が近い順の並び替え、「あと○日」表示、状態表示（開催中・まもなく終了・開始待ち・未発表など）

## データについて

- 掲載データの正本は、別途管理している収集データ（セール/キャンペーンと福袋2027の一覧）です。価格・日程は公式発表など出典を確認できたものだけを載せています。
- Amazon.co.jp のセール日程は、Amazon公式プレスの発表に基づいて掲載しています（個別商品の価格などは載せていません）。

## 再生成方法

```bash
python3 build_site.py
```

`build_site.py` が正本データを読み取り、`index.html` / `robots.txt` / `sitemap.xml` を生成します。更新履歴は `history.json` に追記する形で残します（過去の履歴は消しません。訂正時は「訂正：」と明記します）。

## Search Console / GA4 の受け入れ準備

- Search Console の所有権確認ファイル（`google*.html`）はリポジトリ直下に置き、再生成でも消しません。登録の手順は `SEARCH_CONSOLE_GUIDE.md` を参照。
- GA4 は `pages_extras.json` の `ga4_measurement_id` に測定IDを入れると、再生成時に自動でタグが入ります（空の間はタグを出しません）。
- ジャンルのイラストは `images/` フォルダに置き、`build_site.py` のテンプレート（GENRE_IMG）から参照します。再生成でも消えません。出典はいらすとや（19点以内に抑制）＋自作SVG 2点です。
- 楽天アフィリエイト広告は `pages_extras.json` の `rakuten_ad.url`（Ryo本人のリンク、出典は `~/workspace/fukugyou/rakuten-afi/links.md`）を設定すると、PR表記つき広告枠がトップと下部に出ます（空の間は枠を出しません）。

## 注意

このサイトは非公式の個人まとめです。最新の正確な情報は、各項目に記載の公式ページでご確認ください。
