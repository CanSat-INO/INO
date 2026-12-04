# CanSat-lab 3担当C++＋Gazebo統合試験ガイド

## 1. 目的
Main・Drive・CameraのC++アダプターとGazeboを、
CanSat-labのGUIから起動・停止する。

現時点では検証用サンプルによる試験。
実際のミッションコードやCamera撮影は未検証。

## 2. 必要な環境
- Windows＋WSL2＋WSLg、またはGUI付きUbuntu
- Ubuntu 24.04：ROS 2 Jazzy＋Gazebo Harmonic
- Ubuntu 26.04：ROS 2 Lyrical＋Gazebo Jetty
- CMake、C++コンパイラ、Python、PySide6

初回セットアップは `docs/setup/README.md` を参照。

開発ブランチ：`feature/main-extension-integration`
現時点では正式配布されていない。

## 3. SDKビルド
リポジトリ直下で以下を実行する。

    export INO_SDK_BUILD_DIR="$HOME/ino-sdk-three-role"
    bash scripts/build-module.sh main
    bash scripts/build-module.sh drive
    bash scripts/build-module.sh camera
    "$INO_SDK_BUILD_DIR/ino_sdk_test"

既存のビルド先を使用する場合は、上書きの可否を
確認する。初回は未使用の保存先を選ぶ。

## 4. GUI起動
依存環境を確認する。

    bash scripts/doctor.sh

GUIを直接起動する。

    export CANSAT_GUI_PYTHON="$HOME/cansat_gui_venv/bin/python"
    bash tools/module_test_lab/launch_v13_4.sh --legacy

GUI用Pythonの場所は各自の環境に合わせる。
既存の更新機構は使用しない。

## 5. GUI操作
1. 「自律走行・降下・SIL」を開く
2. 「仮想センサー単独（外部ROS接続）」を選ぶ
3. 「3担当C++（検証用サンプル＋Gazebo）」を選ぶ
4. SDKビルド先を設定する
5. 未使用のROS_DOMAIN_IDを設定する
6. 実時間の上限を設定して「起動」を押す

## 6. 起動・終了の判定
起動時：

    READY: 3担当C++統合試験

GUIの停止ボタンを押した場合：

    STOP: 終了要求を受信
    CLEANUP: 終了処理完了

時間制限に到達した場合：

    TIMEOUT: 実時間の上限に到達
    CLEANUP: 終了処理完了

終了コード：
- 0：通常停止
- 124：タイムアウト
- その他：エラーを含むログを確認

READYや終了コード0はミッション成功を意味しない。

## 7. 実験ログ
保存先：
`ros2_ws/src/ino_mission_sim/logs/lab-*`

主なファイル：
- input.json：実行条件
- controller.log：GUI側ログ
- integrated-bench.log：仮想ベンチ
- integrated-main.log：Main
- integrated-drive.log：Drive
- integrated-camera.log：Camera
- module-events.jsonl：イベント記録

実験記録は勝手に削除・公開しない。

## 8. 検証状況
確認済み：
- 3担当SDKビルド
- GUIからの統合試験起動
- DriveとGazeboの連携
- 通常停止
- 自動タイムアウト
- 起動途中のタイムアウト
- 既存53件の回帰テスト

未確認：
- 他の班員PCでの導入
- 実際のミッションコードとの統合
- Cameraの実画像取得
- Mac環境での実行

正式配布前に別PCで再現確認を行うこと。
