# Gazebo通し試験（初期版）

Module Test Labの「Gazebo 通し試験」から実行する。標準フィールドに対応する。初期値はReference MainとMock Drive・Camera。Main ControllerのSDK Main、Drive・CameraのExternalを選ぶと、実行時に担当CPPをビルドする。現状のReferenceは東向き直進専用で、ゴール北座標は0に固定する。

放出高度、上昇時間、風、Seed、東向きゴールを指定できる。初期値は放出0.5m、上昇3秒、無風、Seed 27、東0.25m。数値は仮想試験用の仮定であり、実機や競技条件の推奨値ではない。**実動試験の条件はフィールドと数値の初期値**。

「実行」でGazeboと選択したControllerを起動し、現在フェーズとログを表示する。「停止」は子プロセスを停止し、中断として記録する。開始時のプロジェクトIDを固定し、プロジェクト別の履歴から結果、センサー・状態イベント、評価用真値、画像、ログを選択できる。完了は独立した真値によるゴール位置と停止の確認を含む。Controllerの入力に真値は渡さない。

実行にはUbuntu 26.04、ROS 2 Lyrical、Gazebo Jetty、Zenoh、g++、NumPy、PyYAMLが必要。Gazeboを動かせない場合は既存の「高速数値試験」を使う。同一PCのUbuntu 26.04 WSLで初期条件1回のGUI操作・完走・左右画像・履歴を確認した。GUIの停止ボタンによる中断、別PC・Mac arm64・実機は未検証。

## SDK MainとExternalの試験

標準はReference Main＋Mock Drive/Cameraです。SDK MainやExternalを選ぶ手順は[担当CPPの接続手順](../hybrid_trials/README.md#担当cppを試す)を参照してください。
