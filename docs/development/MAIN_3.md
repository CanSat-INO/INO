# Main 3　結合と実測

[担当の目次](MAIN_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

GUIの「Gazebo 通し試験」でSDK Mainを選び、相手をMockにして「実行」。後からExternalへ1担当ずつ切り替えます。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `MainScaffold::update`、基板側 `cansat/main/src/main.cpp` です。
2. `drive`・`camera` の状態を見て、合意した条件で `MainOutputs` の要求を作ります。実機では `setup()` に初期化、`loop()` に周期入力をつなぎ、まずモーターを使わず軸・単位・時刻・欠損を記録します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

`module-events.jsonl` で要求と応答を追い、再起動・確認欠損時に駆動要求が出ないこと。実測で閾値を見直し、班の合意と実機試験結果を添えます。

**次へ** [変更をGitHubに提出する](../setup/TEAM_WORKFLOW.md#3-変更をgithubに提出する)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
