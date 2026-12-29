# ブラウザ版 キーボード認識の案内 仕様書

作成日: 2026-12-29 / 状態: 実装済み

## 1. 目的

まだ許可していないキーボードは、ブラウザ標準のダイアログ（画面の左上あたりに出る）でしか選べない。WebHID の制約で、
ツール側のダイアログには置き換えられない（`web-start-page-spec.md` §2）。そこで、ダイアログが出ている間はツール側に
案内を出し、選ばれなかったときは確認点を示す。

## 2. 動作

対象は「キーボードの認識を開始する」と「別のキーボードを接続」の 2 つのボタン。押す回数は今と同じ 1 回。

```mermaid
stateDiagram-v2
    [*] --> 起動画面
    起動画面 --> 案内中: どちらかのボタンを押す<br/>（同時にブラウザのダイアログが開く）
    案内中 --> 選択済み: キーボードを選んで「接続」
    案内中 --> 確認点: 選ばずに閉じた / エラー
    確認点 --> 案内中: 「もう一度選ぶ」
    確認点 --> 起動画面: 「閉じる」/ Esc
    選択済み --> [*]: 案内を消し、今までどおり接続または一覧に追加
```

- 案内は、ブラウザのダイアログを開く**前**に表示する。ダイアログはクリックの処理の中ですぐに開く（間に待ちを入れると、
  ブラウザがユーザー操作と認めず開かないことがある）。
- 案内中はボタンを出さない。ブラウザのダイアログはページ側から閉じられないため。
- 「もう一度選ぶ」は、許可済みの一覧が出ていれば「別のキーボードを接続」、出ていなければ「認識を開始する」と同じ動作。
- 1 台のキーボードに対してブラウザが複数の項目を返すことがある。その中から Vial 用の項目を選ぶ。今は 2 つ以上返ると
  何も起きずに終わるが、この案内を入れると「選ばれなかった」と誤って表示することになるため、あわせて直す。

## 3. 画面

ページ全体を半透明の黒（55%）で覆い、中央にカードを 1 枚出す。色は起動画面のカードと同じ変数を使う。

| 要素 | 案内中 | 確認点 |
|---|---|---|
| 見出し | `chooser_title` | `chooser_none_title` |
| 本文 | `chooser_text` | なし |
| 箇条書き | なし | `chooser_checks`（3 項目） |
| ボタン | なし | 「もう一度選ぶ」「閉じる」 |

## 4. 文言

| キー | 日本語 | English |
|---|---|---|
| chooser_title | キーボードを選んでください | Pick your keyboard |
| chooser_text | 画面の左上あたりに、ブラウザのキーボード一覧が出ています。使うキーボードを選んで「接続」を押してください。 | The browser is showing a list of keyboards near the top left of the window. Pick yours there and press "Connect". |
| chooser_none_title | キーボードが選ばれませんでした | No keyboard was picked |
| chooser_checks 1 | キーボードがパソコンに接続されていますか。USB の場合は、充電専用ではないケーブルを使ってください。 | Is the keyboard connected to this computer? With USB, use a data cable, not a charge-only one. |
| chooser_checks 2 | Bluetooth の場合は、先に OS の設定でペアリングしてください。 | With Bluetooth, pair it in the system settings first. |
| chooser_checks 3 | 一覧に出るのは、Vial に対応したキーボードだけです。 | Only keyboards with Vial support are listed. |
| chooser_retry | もう一度選ぶ | Pick again |
| chooser_close | 閉じる | Close |

## 5. 実装の範囲

`web/src/index.html` だけ。アプリ版と Python 側は変えない。

| 名前 | 役割 |
|---|---|
| `#chooser_guide` / `#chooser_card` | 覆いとカード |
| `chooser_guide(state)` | `"waiting"`（案内中）、`"none"`（確認点）、`""`（消す）を切り替える |
| `choose_keyboard()` | 案内を出してダイアログを開き、結果に応じて案内を切り替える |
| `chooser_retry()` | 案内を消して、該当するボタンの動作をやり直す |

## 6. テスト

`src/main/python/test/test_web_chooser_guide.py`。ページの関数を取り出し、偽の `navigator.hid` を使って node で動かす。
実物のキーボードには触れない。ブラウザのダイアログそのものは自動化できないため、見た目と位置は実際のブラウザで確認する。
