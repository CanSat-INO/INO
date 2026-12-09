# Gazebo 通し試験

## 標準条件で開始する

1. [配布SHAのLab](../../docs/setup/TEAM_QUICKSTART.md)を起動し、プロジェクトを開きます。「Gazebo 通し試験」で初期値を使います。標準Gazebo、電源投入から、INØクレーン、放出高度0.5 m、上昇3秒、無風、Seed 27、ゴール東0.25 m、北0 mです。数値は仮想試験用です。
2. 「Gazebo を表示」にチェックし、「実行」を押します。外すとヘッドレスです。標準構成は **Reference Main＋Mock Drive/Camera** です。Referenceは東向き直進用です。竹崎フィールドはこの画面の対象外です。
3. 正常時は待機からクレーン上昇・降下、地上フェーズへ進み、「完了 · 完了 1/1」が表示されます。独立した真値で停止とゴール位置を確認して完了します。3秒の実時間期限内に、終了受付時の時計と最後の受信済み観測より新しい、停止・ゴール内の観測が必要です。Mainには評価用真値を渡しません。途中で止める場合は「停止」を押して、中断・ログ保存を待ちます。

## 担当CPPで実行する

Mainを試すには「Main Controller」で「SDK Main（担当CPP）」を選びます。Drive・Cameraを試す場合は各欄で「External（担当CPP）」を選びます。選択した担当CPPは同じ作業ツリーから実行時にビルドされます。実行環境はUbuntu 26.04、ROS 2 Lyrical、Gazebo Jetty、Zenohです。[担当別の接続手順とビルド記録](../hybrid_trials/README.md#担当cppを試す)

## 結果を開く、空中の軌跡を見る

1. 必要に応じて「履歴を更新」を押し、現在のプロジェクトの試験を選びます。下の成果物一覧から `result.json` を選ぶと本文をプレビューできます。「成果物を開く」で外部表示できます。
2. `spec.json` は実行条件、`trial-run.json` は条件・実行状態・成果物の一覧です。`result.json` は終端状態、`module-events.jsonl` はモジュールのイベント、`mission-truth.jsonl` は評価用真値です。CSVには `bench-clock.csv` と `process-cpu.csv` などの計測が入り、`timing-summary.json` と各ログで診断できます。
3. 履歴を選んだまま「Gazebo で数値飛行を再生」を押します。別のGazeboワールドに保存済みの数値飛行が描画されます。「停止」または再生用Gazeboを閉じて終了します。これは試験後の再生です。試験中の空中ライブ表示は後続です。

## 動かない場合

ステータスの停止フェーズと失敗理由、保存先を確認し、履歴から `build.log`、`gazebo.log`、`bench.log`、`resident.log`、`timing-summary.json` を開きます。起動直後の失敗では実行フォルダの親の `hybrid-launch.log` も確認します。Gazebo表示が開かない場合は[診断ガイド](../../docs/setup/TROUBLESHOOTING.md)を参照し、必要に応じてヘッドレスか「高速数値試験」を使います。実測結果と確認した環境は[配布チェックリスト](../../docs/setup/RELEASE_CHECKLIST.md)に記録します。
