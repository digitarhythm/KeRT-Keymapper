# テーマ「KeRT Light」「KeRT Dark」 仕様書

作成: 2026-12-26 / 前提: [theme-menu-spec.md](theme-menu-spec.md)、[kert-color-arc-spec.md](kert-color-arc-spec.md)

## 1. 要件

1. 「KeRT Color」を「**KeRT Dark**」に改名する。見た目は変えない。
2. 「**KeRT Light**」を新しく作り、デフォルトにする。上流の「Light」の背景色とキーの色を入れ替えた配色にする。
3. 上流の「Light」は、そのまま残す。

## 2. KeRT Light の配色

| 場所 | Light | KeRT Light |
|---|---|---|
| 背景(Window、Button) | `#efebe7` | **`#c0c0c0`** |
| キー | `#c0c0c0` | **`#efebe7`** |
| マウスを乗せたタブなど | `#b0b0b0` | `#dfdbd7`(キーより少し暗い) |
| LT・Mod-Tap などのキーの内側 | `#d4d4d4` | `#ffffff`(キーより明るい) |
| 無効な文字 | `#bebebe` | `#808080`(背景とほぼ同じ色になり、読めないため) |
| 枠線(Mid) | なし | `#8c8c8c` |
| キーの文字、選択色、入力欄(白)など | - | Light と同じ |

角丸や枠線など、KeRT 独自の見た目は KeRT Dark と同じものを付ける。
キーの色はテーマごとに切り替わる。KeRT Light 以外のテーマのキーは、今までどおり `#c0c0c0`。

## 3. メニューと、保存済みの選択

並びは System、KeRT Light、KeRT Dark、上流の 11 種。

| 保存されている名前 | 起動時のテーマ |
|---|---|
| なし、知らない名前 | KeRT Light |
| KeRT Color | KeRT Dark(自分で選んだ見た目を変えない) |
| そのほか、メニューにある名前 | そのまま |

```mermaid
flowchart LR
    S[保存された名前] --> C{KeRT Color?}
    C -- はい --> D[KeRT Dark]
    C -- いいえ --> M{メニューにある?}
    M -- はい --> K[その名前のまま]
    M -- いいえ --> L[KeRT Light]
```

## 4. Web 版の開始ページ

配色は、デフォルトのテーマ(KeRT Light)に合わせる。今までと同じく、選んだテーマには連動しない。

## 5. テスト

`test_kert_light.py`(新規)と、`test_theme.py`、`test_web_start_page.py` などの名前とデフォルトの変更。
