# Mainの結合と実センサー確認

[担当の目次](MAIN_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**軽量構成** `main_smoke.cpp` に「放出未確認」「着地未確認」「展開未確認」を別ケースで追加します。`MainScaffold::update` がそれぞれの状態で駆動を要求しないことと、再起動後に実状態を再確認することを検査します。分離と展開は合意した機構確認を入力とし、保存済み状態だけで再実行しません。

**Gazebo結合** ホームの「Gazebo 通し試験」でSDK Main、Drive・CameraはMockを選び「実行」。目標地点への移動は `MainInputs.goal` と有効な位置・方位を照合し、走行許可がそろったケースで `makeDriveCommand` から指令を出します。要求を出す正常系は `diagnostic == ino::Error::None` も検査します。走行はさらに `Driving`、有効なIMU・GNSS・姿勢、許可と有効な指令が必要です。展開は放出・着地の確認と要求ID・期限、撮影は増加する撮影IDと期限を検査します。初期の落下・着地判定だけの試験は状態と出力禁止を確認します。[Main出力の変換条件](../../examples/module_adapters/resident.cpp)

撮影は `MainOutputs.capture` のIDで追います。相手を1担当ずつExternalに替え、`module-events.jsonl` と `result.json` で要求・応答を確認します。スタック時は速度要求と実測が乖離する入力を与え、停止と復帰条件を班で確認します。Gazeboが使えないPCではログを受け取って確認し、実行は利用可能なPCで行います。

**実機** [基板側main.cpp](../../cansat/main/src/main.cpp) の `setup()` にセンサー初期化、`loop()` に時刻付き取得を接続します。まず静置記録で軸・単位・オフセットを確認し、校正係数と鮮度の根拠を実測ログへ残します。時計ドメインをまたぐ比較の前に時刻変換の定義を確認します。[基板の検証手順](FIRMWARE.md)

**完了条件** 仮想結合の要求・応答と、実機の生値・校正後値・異常時を追跡できます。

**次へ** [提出方法](../setup/TEAM_WORKFLOW.md#3-変更をgithubに提出する)。
