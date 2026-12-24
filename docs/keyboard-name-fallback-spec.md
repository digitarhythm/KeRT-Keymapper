# 製品名が取れないキーボードの名前を補う

作成: 2026-12-25 / 前提: [undefined-keyboard-name-spec.md](undefined-keyboard-name-spec.md)

## 1. 背景

Windows の Chrome で BLE 接続のキーボードを使うと、WebHID の `productName` が空になり、「Undefined Keyboard」と
表示される。Windows の HID API が BLE 機器の製品名を返さないためと考えられる。Mac では取れる。
一方、Lanya Tabula は BLE 接続でも、Vial 定義(`vial.json`)の `name` を読み出せる。

## 2. 要件

1. 名前は次の順に探し、最初に見つかったものを使う。

   | 順 | 名前の出どころ | 使える時点 |
   |---|---|---|
   | 1 | HID の製品名(`product_string` / `productName`) | 接続前から |
   | 2 | Vial 定義の `name` | 接続後 |
   | 3 | そのブラウザが覚えている名前(Web 版のみ) | 接続前から |
   | 4 | "Undefined Keyboard" | - |

2. 接続して定義を読んだら、右上のドロップダウンと「About」に、見つかった名前をすぐ反映する。
3. Web 版は、1 か 2 で分かった名前を VID/PID ごとに `localStorage`(`kert_keyboard_names`)へ保存し、
   次回から接続前の一覧にも使う。
4. `localStorage` が使えない・内容が壊れているときは、名前を覚えないだけで、接続はできる。
5. 製品名が取れるキーボードの表示は、今までと変わらない。

```mermaid
sequenceDiagram
    participant P as ページ(index.html)
    participant A as アプリ(Python)
    participant K as キーボード
    P->>P: 一覧を表示(productName → 覚えた名前 → Undefined Keyboard)
    P->>A: 接続(product_string、remembered_name)
    A->>K: 定義を読む
    K-->>A: name = "Lanya Tabula"
    A->>A: ドロップダウンを更新
    A->>P: vialglue.save_keyboard_name("Lanya Tabula")
    P->>P: VID/PID とセットで保存
```

## 3. 制限

- 初めて接続する前の一覧は「Undefined Keyboard」のまま。
- 定義に `name` がない機種(TReK WithTK、TReK Rouge)は、製品名が取れる接続(USB など)で一度認識させると覚える。
- 同じ VID/PID を使う別の機種は区別できない。その場合も、定義に `name` があれば接続後は正しい名前になる。

## 4. テスト

`src/main/python/test/test_keyboard_name.py`、`test_web_start_page.py::test_undefined_keyboard_name_on_the_web_page`
