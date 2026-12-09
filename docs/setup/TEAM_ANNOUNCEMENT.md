# 班員に配る開発案内

最初に[班員の開発スタートガイド](TEAM_START.md)を開いてください。初日の目標は環境を入れて、担当コードのPC試験を1回動かすことです。Test Labを開いたら **「班のプロジェクトに参加」** を選びます。**参加用リンクや共有ファイルはSlackなどでシミュレーション担当に聞いてください。**

| 担当 | 最初に取り組むこと |
|---|---|
| [Main](../development/MAIN_GUIDE.md) | 通常降下と放出なしの仮想センサーを見比べ、落下検知を作る |
| [Camera](../development/CAMERA_GUIDE.md) | 画像1枚を検査し、基板1枚で左右を順に撮る準備をする |
| [Drive](../development/DRIVE_GUIDE.md) | 直進指令の後、指令が途切れたら停止する試験を書く |
| [画像処理](../../ros2_ws/src/ino_vision/README.md) | 同じ録画と校正でBMとSGBMの結果を比べる |
| [班長・地上局](../../ground_station/INO_DEVELOPMENT.md) | Camera担当と撮影IDを一つ決め、地上局の保存と応答を追う |

最初のPRには、使った版、入力、期待した結果、実際の結果を添えてください。
