# 駆動停止・エンコーダー・実機試験

[担当の目次](DRIVE_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**軽量構成** [DriveGate](../../interfaces/include/ino/safety.hpp) と `cansat/development/tests/sdk.cpp` で、セッション・展開許可・期限の検査を確認します。停止・再起動時の試験は有効指令→欠損→新セッションの順にし、新しい指令が来るまで目標速度が出ないことを確認します。

**結合** Gazebo通し試験でDriveだけExternalにし、`module-events.jsonl` でMainからの指令と停止を追います。C++アダプターは受理した指令のIDで `diagnostic == ino::Error::None` かつ上限内の `simulated_twist` が返ると `motor` を送ります。PC試験の直進例と同様に、結合前にこの3点を確認します。基板でのPWMは基板側で検証します。[Drive出力の変換条件](../../examples/module_adapters/resident.cpp)軽量構成のPCでは共有されたログを用い、実際の結合はGazeboが動くPCで行います。

**実機** [基板側main.cpp](../../cansat/drive/src/main.cpp) の `setup()` に合意したドライバーと停止状態の初期化、`loop()` に周期入力と出力の反映を接続します。ピン・PWM方式・停止出力・展開確認はハード班と確認します。最初に無駆動で停止・期限切れ・リセット時の出力を計測し、許可条件を満たした後で直進と旋回を試します。エンコーダーは左右・符号・カウント間隔を記録し、`DriveInputs.encoder` の有効性を確認して目標と実測を比較します。閉ループ制御が必要なら、出力上限と欠損時の停止を試験表に含めてから導入します。[基板の検証手順](FIRMWARE.md)

**完了条件** 指令途絶からの停止時間、左右の方向・目標と実測、再起動・異常時の停止を記録できています。

**次へ** [提出方法](../setup/TEAM_WORKFLOW.md#3-変更をgithubに提出する)。
