# Main担当の開発手順

Mainはセンサーの時系列から「いま機体はどの状態か」を判断し、DriveやCameraへ要求を出します。最初に作るのは落下検知です。PCの数値試験なら、他担当の完成を待たずに、同じ降下を何度でも比較できます。[ブランチと環境の準備](../setup/TEAM_START.md)

## 1. 編集前に、通常降下と放出なしを比べる

リポジトリ直下で実行します。各実行の保存先は端末に表示されます。

```bash
bash scripts/test-module.sh main
bash scripts/simulate-main.sh crane
bash scripts/simulate-main.sh no-release
```

`timeseries.png` で地上待機・上昇・降下の違いをつかみ、`sensors.csv` でその時点に実際に渡ったIMU・気圧の値と有効性を読みます。初期の担当コードでは両ケースとも判定なしです。シミュレーターの正解時刻は結果との照合に使います。[センサー列と正解時刻の読み方](../../tools/sim_trials/README.md)

## 2. 落下開始を検知する（最初のPR）

1. [MainScaffold.h](../../cansat/development/include/MainScaffold.h) の `MainInputs` と `MainOutputs` を開きます。入力は `sensors.imu`、`sensors.barometer`、現在時刻など、出力は `state`、`diagnostic`、各要求です。呼出しをまたぐ状態や観測履歴は `MainScaffold` のメンバーに置けます。
2. [main_smoke.cpp](../../cansat/development/tests/main_smoke.cpp) の `main()` に、同じcontrollerへ待機中→降下中の入力を順に渡すケースを追加します。期待するtickで `state == ino::MissionState::Descent`、放出なしでは降下扱いしないことを検査します。既存の古い無効GNSSの試験も残します。
3. [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `MainScaffold::update` に判定をつなぎます。IMUの各軸は空値を取り、気圧は過去の数値が残るので、先に各センサーの `meta.valid` を確認します。使用した入力・単位・判定を継続する条件を記録します。試験用の閾値は仮値です。
4. 手順1の3コマンドを再実行します。PRには通常降下の検知時刻、放出なしでの誤検知の有無、禁止された出力要求の件数を載せます。判定を開発している間は `drive.enable` を偽、`deploy` を空に保ちます。

## 3. 着地候補と着地確定を分ける

同じ `update` で、降下後の衝撃を候補にし、その後の静止を追って確定する処理を作ります。`evaluateRelease`・`evaluateLanding` は整理先の空関数です。判定に使う場合は `update` から呼び出し、結果を `MainOutputs.state` に反映します。数値試験の既定対応は `LandingCheck` が候補、`Separation` が着地確定の記録です。状態を記録する段階では機構への要求は出しません。

まず `bash scripts/simulate-main.sh soft-landing` で小さい衝撃、次に同じコマンドの引数を `no-contact` にして接地しないケースを試します。`events.csv` の遷移時刻を `result.json` の評価と照合し、早期確定・未検知・遅延を分けて記録します。引数なしでセンサー欠損・遅延も試せます。採用する閾値と許容遅延は実測後に班で決めます。

## 4. 再起動と他担当への要求を試す

- **再起動**　`main_smoke.cpp` に、判定途中でcontrollerを作り直すケースを加えます。起動直後や保存状態と実際の機構状態が矛盾するとき、再確認まで分離・展開・走行を要求しないことを確認します。後に永続化を接続するときの入口は `restoreState`・`saveState` です。
- **走行・撮影**　`update` でDriveの状態と展開完了の確認を受け、許可条件がそろったケースに限って走行要求を作ります。走行指令には `MainInputs::makeDriveCommand`、撮影には `MainOutputs.capture` を使います。未確認・期限切れ・停止要求のケースも追加し、相手担当と同じ要求IDを追います。[SDKの安全条件](../setup/INO_SDK.md)
- **結合・基板**　[Gazebo通し試験](../../tools/hybrid_trials/README.md#担当cppを試す)でSDK Mainを選び、Mock相手に状態遷移と要求順を確認してから担当モジュールを接続します。[基板側のmain.cpp](../../cansat/main/src/main.cpp) は現在 `setup()` の固定入力と `loop()` の例示サンプルです。実センサーをつなぐ段階で取得処理をここから呼び、品質・単位・時刻を合わせた入力を同じcontrollerへ渡します。PlatformIOでのビルドは `pio run -d cansat/main` です。

[リポジトリの見取り図](README.md) · [担当ベンチと再ビルドの手順](TESTING_GUIDE.md)
