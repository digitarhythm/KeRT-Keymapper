# 「キーマッピング」「各種定義」モードボタン 仕様書（2026-10-10）

> 2026-12-26: 「KeRT Color」は「KeRT Dark」に改名し、デフォルトは新しい「KeRT Light」になった。[kert-light-dark-spec.md](kert-light-dark-spec.md)

## 1. 目的

これまで上部のタブに「Keymap」と、Macros・Tap Dance などの定義のタブが一列に並んでいて、キーを割り当てる作業と
各種の定義を作る作業が混ざって見えていた。ヘッダーにモードの切り替えボタンを置き、二つを分ける。

## 2. 画面

- ヘッダーのロゴの右に、大きめのボタン「キーマッピング」「各種定義」（英語表示 Key mapping / Definitions、
  `kert_ja.ts` の `MainWindow`）を並べる。高さはキーボード名のセレクターと同じ、フォントもセレクターと同じ大きさ。
  どちらか一方だけが押された状態（チェック可能、排他）。
- **キーマッピング**（起動時）: 上部のタブには Keymap だけを入れ、タブバーは隠す。今の Keymap タブと同じ画面になる。
- **各種定義**: Keymap 以外の、使えるエディタのタブ（Layout・Macros・Lighting・Tap Dance・HostOS・Combos・Key
  Overrides・Alt Repeat Key・QMK Settings・Matrix tester・Firmware updater のうち有効なもの）を並べ、毎回 Macros を
  選んだ状態で開く（Macros が無いときは先頭。§7 でタップダンスに変更）。

```mermaid
stateDiagram-v2
    [*] --> キーマッピング
    キーマッピング --> 各種定義: 「各種定義」を押す（Macros を選択）
    各種定義 --> キーマッピング: 「キーマッピング」を押す
    note right of キーマッピング: タブは Keymap だけ、タブバーなし
    note right of 各種定義: Keymap 以外のタブ
```

## 3. 実装（`main_window.py`）

- `self.mode`（`"keymap"` / `"definitions"`）、`set_mode(mode)`、`in_mode(label)`。
- `refresh_tabs()`: 有効で、かつ今のモードに入るエディタだけをタブにする。エディタを包む `EditorContainer` は
  `self.tab_pages` に取っておき、モードを切り替えても作り直さない（ブラウザ版で作り直しは重い）。タブバーは
  各種定義モードでだけ表示する。
- `tab_bar_left()`: タブバーが隠れているときは `None`（キーマッピングモードではレイヤーボタンの列をタブバーの左端に
  そろえない）。

## 4. テスト

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_buttons_right_of_the_logo` | ロゴの右、セレクターの左に「Key mapping」「Definitions」の順。セレクターと同じ高さ、既定より大きいフォント、チェック可能 |
| `test_mode_buttons.py::test_starts_in_key_mapping_mode` | 起動時はキーマッピング: タブは Keymap だけ、タブバーなし |
| `test_mode_buttons.py::test_definitions_show_the_other_tabs_macros_first` | 各種定義: Keymap 以外の有効なタブ、Macros が選ばれ、タブバーあり。戻すと Keymap だけ |
| `test_mode_buttons.py::test_definitions_open_on_macros_each_time` | 別のタブを見ていても、各種定義を開き直すと Macros |
| `test_mode_buttons.py::test_editors_kept_between_modes` | モードを切り替えてもエディタの入れ物は同じもの |
| `test_mode_buttons.py::test_mode_buttons_translated` | 日本語訳「キーマッピング」「各種定義」 |

既存のテストのうち、上部のタブを使うものは各種定義モードに切り替えてから調べるように直した（`test_gui.find_tab`
は探すタブに合わせてモードを切り替える）。Web 版の同梱フォント（`web/src/fonts/kert-ja.otf`）は「各種」などの
新しい文字を含むよう `web/make_font_subset.py` で作り直した。

## 5. 調整（2026-10-10）

- 2 つのボタンの横幅を、広い方（「キーマッピング」）にそろえる（`setFixedWidth`）。
- フォントをキーボード名のセレクターより `MODE_FONT_SMALLER = 2` ポイント小さくする（16 → 14pt。既定は 12pt）。
- 各種定義のタブの並びを次の順にし、タブ名を国際化する（`tr("MainWindow", label)`、`kert_ja.ts`）。一部の
  キーボードにだけあるタブ（Layout、Lighting、Firmware updater）は最後に置き、英語のまま。開いたときに選ぶのは
  これまでどおり Macros（マクロ）。

| 順 | 英語 | 日本語 |
|---|---|---|
| 1 | Tap Dance | タップダンス |
| 2 | HostOS | ホストOS |
| 3 | Combos | コンボ |
| 4 | Macros | マクロ |
| 5 | Key Overrides | キー上書き |
| 6 | Alt Repeat Key | 代替キー |
| 7 | QMK Settings | QMK設定 |
| 8 | Matrix tester | キーテスター |

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_buttons_right_of_the_logo` | 2 つのボタンが同じ幅、フォントは既定より大きくセレクターより小さい |
| `test_mode_buttons.py::test_definitions_show_the_other_tabs_macros_first` | タブの並びが上の表の順 |
| `test_mode_buttons.py::test_mode_buttons_translated` | 8 つのタブ名の日本語訳 |
| `test_i18n.py::test_tab_labels_not_in_catalog` | 各種定義の 8 つだけ訳し、ほかのエディタのタブ・下段のタブ・QMK Settings 内のタブは英語のまま（以前の「タブは訳さない」方針を変更） |
| `test_i18n.py::test_install_ja_translates` | Keymap は英語、Tap Dance は「タップダンス」 |

## 6. 調整 2（2026-10-10）

- 2 つのボタンの高さを、キーボード名のセレクターの `MODE_HEIGHT_RATIO = 0.8` 倍にする（53 → 42 px）。
- 下段（キーコードの一覧）のタブ名も国際化する（`tr("TabbedKeycodes", tab.label)`、`kert_ja.ts` の
  `TabbedKeycodes` コンテキスト）。ISO/JIS・Quantum・MIDI は英語のまま。

| 英語 | 日本語 |
|---|---|
| Basic | 基本 |
| ISO/JIS | ISO/JIS |
| Layers | レイヤー |
| Quantum | Quantum |
| Backlight | バックライト |
| App, Media and Mouse | メディア・マウス |
| Tap Dance | タップダンス |
| HostOS | ホストOS |
| User | ユーザー定義 |
| Macro | マクロ |

- `TabbedKeycodes.recreate_keycode_buttons()` は、作り直す前に選んでいたタブを、表示名（訳されている）ではなく
  英語のラベル（`currentWidget().label`）で覚えて選び直す。表示名で比べていたため、訳すと選んでいたタブが
  戻らなくなっていた。
- Web 版の同梱フォントを作り直した（「基本」などの新しい文字）。

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_buttons_right_of_the_logo` | 2 つのボタンが同じ高さで、セレクターの 0.7〜0.85 倍、文字より十分高い |
| `test_i18n.py::test_editor_labels_translated` | 下段のタブが日本語（ISO/JIS・Quantum はそのまま）。作り直しても選んでいたタブ（レイヤー）のまま |
| `test_i18n.py::test_tab_labels_not_in_catalog` | 下段のタブは ISO/JIS・Quantum・MIDI 以外が訳の対象 |
| `test_i18n.py::test_install_ja_translates` | 「App, Media and Mouse」→「メディア・マウス」、Quantum はそのまま |

## 7. 調整 3（2026-10-10）

- 各種定義モードを開いたときに選ぶタブを Macros からタップダンス（Tap Dance）に変える（無いキーボードでは先頭）。
- KeRT Color 以外のテーマでは、押されているモードボタンがほとんど目立たなかった（KeRT Color のスタイルシートは
  押されたボタンを選択色で塗るが、ほかのテーマは Qt 標準の見た目で、差がわずか）。モードボタンに `modeButton`
  属性を付け、KeRT Color 以外のテーマにだけ次の規則（`branding_theme.MODE_BUTTON_STYLE`）を足す。
  KeRT Color は今の見た目（3px の枠、10px の角丸）のまま。

```css
QPushButton[modeButton="true"]:checked {
    background-color: palette(highlight);
    color: palette(highlighted-text);
    border: 2px solid palette(highlight);   /* 枠を指定すると、陰影のない平らな塗りになる */
    border-radius: 6px;
}
```

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_definitions_show_the_other_tabs_macros_first` / `test_definitions_open_on_tap_dance_each_time` | 各種定義を開くとタップダンスが選ばれる |
| `test_mode_buttons.py::test_checked_mode_button_shows_in_every_theme` | Dark・Light・Nord で規則があり、押されたボタンが選択色で塗られる（±30）。KeRT Color には規則を足さない |

## 8. 文字の左右の余白（2026-10-10）

モードボタンの文字の左右に、スタイルの余白に加えて `MODE_SIDE_MARGIN = 12` px ずつ余白を足す。幅は広い方
（「キーマッピング」）の推奨幅 + 2 × 12 px で、2 つのボタンをそろえる。

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_buttons_right_of_the_logo` | どちらのボタンも「幅 − 文字の幅」が 2 × `MODE_SIDE_MARGIN` + 16 px 以上、2 つは同じ幅 |

## 9. 切り替え中の覆い（2026-10-10）

モードボタンを押してから切り替わるまで時間がかかることがある（特にブラウザ版）ので、テーマの切り替えと同じ
半透明の黒の覆いとローディングスピナー（`widgets/busy_overlay.py`。ブラウザ版はページが描く）を出す。

- ボタン → `MainWindow.choose_mode(mode)`: 今のモードなら何もしない。覆いを出し、`THEME_COVER_MS`（50 ms）後に
  `apply_mode()`。
- `apply_mode()`: `set_mode()` で切り替え、新しいページを覆いの下で描き（`centralWidget().repaint()`。覆いを
  外した後に重い描画が残らないように）、覆いを外す。
- `set_mode()` はこれまでどおりすぐ切り替える（テストや `find_tab` から使う）。

```mermaid
sequenceDiagram
    participant U as ユーザー
    participant M as MainWindow
    participant B as 覆い
    U->>M: 「各種定義」を押す
    M->>B: set_busy(True)
    Note over M: 50 ms 待つ（覆いが画面に出る）
    M->>M: set_mode() → 新しいページを描く（repaint）
    M->>B: set_busy(False)
```

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_mode_click_covers_the_window_while_switching` | 押した直後に覆いが出てモードはまだ前のまま。覆いの下で切り替わり、終わると覆いが消える。今のモードのボタンでは何もしない |
| `test_mode_buttons.py::test_web_mode_cover_is_drawn_by_the_page` | ブラウザ版は `vialglue.busy(1)` / `busy(0)` |

## 10. アプリのバージョン表示（2026-11-07）

> 2026-12-26: この表示は外し、バージョンは「KeRT-Keymapper について」に出す（§13）。`app_version()` は §13 で使う。

いま使っているのがどの版か、画面ですぐ分かるように、「各種定義」ボタンの右にアプリのバージョンを出す。

- 表示: `ver 1.5.3` の形（先頭に `ver` と空白）。押せない文字だけの表示（`QLabel`、`self.lbl_version`）。
- 位置: 「各種定義」ボタンのすぐ右（間を少し空ける）、キーボードのセレクターより左。上下はモードボタンの中央に
  そろえる。
- 見た目: モードボタンより小さい文字で、控えめな色（テーマの無効文字の色）。
- 幅: 余裕があれば文字の幅。狭いウィンドウでは縮んで（文字は切れる）、ウィンドウの最小幅を広げない。縦長の
  ウィンドウ（縦向きのタブレットなど）を、表示を足す前と同じ幅まで狭められるようにするため（1.5.4 で最小幅が約 80 px
  広がっていたのを修正）。
- バージョンの出どころ: `main_window.app_version(appctx)`。
  1. `appctx.build_settings["version"]`（`src/build/settings/base.json`。デスクトップ版は fbs、ブラウザ版は
     `webmain` が読み込む）
  2. 無ければ `QApplication.applicationVersion()`
  3. どちらも無ければ空文字で、表示は隠す

```mermaid
flowchart LR
    I[アイコン] --- L[ロゴ] --- K[キーマッピング] --- D[各種定義] --- V["ver 1.5.3"] --- S[...余白...] --- C[キーボード選択]
```

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_app_version_source` | `build_settings` の版を優先、無ければ `applicationVersion()`、どちらも無ければ空文字 |

## 11. 選ばれていないボタンを白背景にする（2026-12-26）

- 選ばれていない（非アクティブの）モードボタンは、背景を白 `#ffffff`、文字を濃い色 `#1f2328`（`key_style.KEY_LEGEND`）にする。
- どのテーマでも同じ。暗いテーマでも読めるように、文字色も固定する。
- 選ばれているボタン（選択色で塗る）は変えない。KeRT Light / KeRT Dark では、枠線と角丸も変えない。
- 上流のテーマと System では、選ばれているボタンと形がそろうように、白い 2px の枠と 6px の角丸を付ける
  （枠がないと、わずかな陰影と角が残る）。
- 押している間は、今までどおりの見た目にする。

```mermaid
flowchart LR
    B[モードボタン] --> C{選ばれている?}
    C -- はい --> H[選択色]
    C -- いいえ --> W[白背景・濃い文字]
```

| テスト | 確認内容 |
|---|---|
| `test_mode_buttons.py::test_unchecked_mode_button_is_white_in_every_theme` | 6 つのテーマで、選ばれていないボタンが白く、文字が濃い。モードを切り替えると白いボタンも入れ替わる |

## 12. 画像とタイトルロゴを白いカードに載せる（2026-12-26）

- 左上のキーボードの画像とタイトルロゴを、**1 枚**のカードにまとめて載せる。
- カードは白 `#ffffff`、角丸 6px、黒 `#000000` の 2px の枠線。どのテーマでも同じ。
- カードの高さはキーボード名の欄と同じにし、ヘッダーを高くしない。内側の余白は、枠線の 2px を含めて左右 8px、上下 4px。
  そのため、画像とロゴは今より 8px 低くなる（縦横比は保つ）。
- 画像とロゴの並びと間隔（6px）は変えない。

```mermaid
flowchart LR
    subgraph C[白いカード・角丸 6px]
        I[画像] --- L[ロゴ]
    end
    C --- K[キーマッピング] --- D[各種定義] --- S[余白] --- N[キーボード名]
```

| テスト | 確認内容 |
|---|---|
| `test_brand_card.py` | 6 つのテーマでカードが白く、角だけが丸く、四辺に 2px の黒い枠がある。画像とロゴの両方が中にあり、余白が 4px 以上。高さはキーボード名の欄と同じ |
| `test_theme.py::test_select_keyboard_icon`、`test_logo_image` | 画像とロゴの高さが、キーボード名の欄より 8px 低い |

## 13. 「KeRT-Keymapper について」のバージョン（2026-12-26）

- 「情報」→「KeRT-Keymapper について」のダイアログの 1 行目に、`KeRT-Keymapper 1.6.0` の形でバージョンを出す。
- バージョンは §10 と同じ `main_window.app_version(appctx)` から取る。以前は `QApplication.applicationVersion()` を直接
  使っていたため、値が設定されないブラウザ版ではバージョンが空だった。
- 「各種定義」の右のバージョン表示（§10）は外す。

```mermaid
flowchart LR
    M[情報メニュー] --> A[KeRT-Keymapper について] --> D["1 行目: 名前とバージョン"]
    B[base.json の version] --> V["app_version()"] --> D
```

| テスト | 確認内容 |
|---|---|
| `test_about_version.py::test_about_box_shows_the_version` | Mac・Windows・ブラウザ版のどれでも、1 行目に `base.json` のバージョンが出る |
| `test_mode_buttons.py::test_no_version_in_the_header` | ヘッダーにバージョンが無い |
