# BLE と USB の二重表示をまとめる 仕様

## 背景

BLE で接続しているキーボードを USB ケーブルでもつなぐと、右上のキーボード選択ドロップダウンに同じキーボードが 2 つ並ぶ。
hidapi はそれぞれを別の HID デバイス(別の `path`)として列挙するためである。

## 要件

1. 同じ VID/PID のキーボードが USB と Bluetooth(BLE を含む)の両方で見えるときは、USB のものだけを一覧に出す。
2. USB を抜けば、BLE のものが再び一覧に出る(列挙のたびに判定するので、特別な処理は要らない)。
3. 同じ VID/PID のキーボードが USB で 2 台つながっているときは、2 台とも出す(同じ型番の別個体をまとめない)。
4. `bus_type` を返さない環境(Linux の hidraw、Web 版など)や、バスが不明(0)のものはまとめない。今までどおり。
5. Vial ブートローダ(`VialBootloader`)やダミーキーボードは対象外。

## 判定

hidapi の `bus_type`: 1 = USB、2 = Bluetooth(macOS では BLE もこれになる)。

```mermaid
flowchart TD
    A[find_vial_devices で列挙] --> B[VialKeyboard を VID/PID ごとに分ける]
    B --> C{同じ VID/PID に bus_type=1 がある?}
    C -- はい --> D[その VID/PID の bus_type=2 を除く]
    C -- いいえ --> E[そのまま]
    D --> F[一覧に出す]
    E --> F
```

## 選ばれている方を USB に変えるとき

BLE のキーボードを選んでいる最中に USB をつなぐと、BLE の `path` が一覧から消えるので、既存の仕組み
(`AutorefreshThread.update` の「今のデバイスが消えたら読み直す」)により USB の方を開き直す。

## テスト

`src/main/python/test/test_ble_usb_dedupe.py`
