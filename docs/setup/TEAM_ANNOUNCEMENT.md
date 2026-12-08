# 班内向け告知文案（未送信）

先行開発用の告知には[今日の担当課題](TEAM_START.md)と班長が共有する開始SHAを使います。以下は正式配布時の文案です。

班員のみなさんへ

CanSat Lab の統合版を使って、Main・Drive・Camera の担当CPPを編集し、PC上で試験できるようにしました。**最終配布SHA：〈資料PRがmainにマージされた後の完全なSHAを記入〉**。配布担当がこの欄を確定してから共有します。統合のコード基準は `861a1fce0bcb0e9381cf0538e4c00c1ef5479c2d` です。

WindowsではWSL2／WSLgとUbuntu 26.04、LinuxではUbuntu 26.04を使います。MacではUbuntu仮想マシンが候補です。Mac・arm64・別PCの実動は未確認です。既に担当コードがある人は、元の作業ツリーと実験データを残し、別cloneやworktreeに配布版を用意してください。[導入と担当別クイックスタート](TEAM_QUICKSTART.md)

1. 配布SHAから自分の担当ブランチを作成し、リポジトリのルートで `bash scripts/setup.sh`、`bash scripts/doctor.sh` を実行します。
2. 同じフォルダの `start-module-test-lab.bat` または `bash tools/module_test_lab/launch_ino.sh` で起動します。「Gazebo 通し試験」で初期設定のまま「実行」を押し、履歴の結果と空中再生の入口を確認できます。
3. 自分の動作を試すときは[担当別の開発ガイド](../development/README.md)を開き、該当する `cansat/development/src/*Scaffold.cpp` を編集します。`test-module.sh` でビルドとテストを行い、数値試験のSDKまたは担当別ベンチで結果を確認します。標準通し試験はReference Main＋Mock Drive/Cameraを使用します。担当CPPはそこへ自動で差し替わりません。

初回の導入で止まった場合は、`git rev-parse HEAD` の結果、Ubuntuの版、表示されたエラー、実行ログを共有してください。既存の担当コードや実験データを上書きして復旧する必要はありません。[更新・復帰と確認済みの範囲](RELEASE_CHECKLIST.md)
