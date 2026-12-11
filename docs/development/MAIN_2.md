# Main 2　着地・入力異常・再起動

[担当の目次](MAIN_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

`soft-landing`（弱い衝撃）、`no-contact`（接地なし）、`sensor-faults`（欠損や遅延）を同じSeedで比較します。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `MainScaffold::update` と `main_smoke.cpp` です。
2. 降下の次に `LandingCheck`、接地後の静止を追って `Separation` を記録します。シミュレーターの正解は試験後の照合に使います。途中でcontrollerを作り直し、確認状態が再取得されるまで各要求が無効になる試験を追加します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

接地なしで確定せず、弱い接地の遅延と欠損時の結果が説明でき、分離・展開・走行の要求が出ないこと。誤確定時は直前の入力と状態を突き合わせます。

**次へ** [結合と実測](MAIN_3.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
