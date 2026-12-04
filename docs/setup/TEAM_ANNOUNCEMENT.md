# 班員向け配布案内（転送用）

CanSat Labの班内開発版を配布します。実行版の固定SHAは `ed8e00557cccc46ef6dccdeaa3b931c413157445` です。Ubuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty / Zenohを使います。

WindowsはWSL2・WSLg、MacはUbuntu 26.04仮想マシン（Apple Siliconはarm64、Intelはamd64）、LinuxはUbuntu 26.04を使います。Mac・arm64・別PCでの実動はまだ確認できていません。[導入と担当別の開始方法](TEAM_QUICKSTART.md)、[Mac導入](MAC_SETUP.md)を参照してください。資料は実行版SHAより後に更新されたものです。

初期導入はUbuntu内でcloneした後、`git switch --detach ed8e00557cccc46ef6dccdeaa3b931c413157445` で版を固定し、自分の開発ブランチを作って `bash scripts/setup.sh`、`bash scripts/doctor.sh`、`bash tools/module_test_lab/launch_ino.sh` を実行します。描画が厳しい場合は `bash scripts/setup.sh --light-dev` と `bash scripts/doctor.sh --light-dev` を使えます。軽量構成ではC++、数値試験、CSV解析、Lab内仮想通信を使えますが、Gazebo・ROS外部接続は別途フル構成が必要です。

「すべての機能」で `Gazebo` を検索すると「Gazebo 通し試験」があります。標準フィールド・初期条件・Reference Main・Mock Drive/Cameraの1回を同一PCで確認済みです。これは試作の仮想試験で、実機の合格や性能を示しません。竹崎、通し試験のExternal、初期条件以外、Mac arm64は未検証です。Gazeboが使えなければ高速数値試験と保存済みCSVを、GitHub共有が使えなければZIPを利用してください。

更新前は作業を保存し、実験・添付・Git管理外のデータを別の場所にバックアップしてください。担当ブランチを強制更新せず、新しいcloneや作業ブランチで確認します。旧版への復帰は旧cloneまたは控えた旧SHAを使い、データは別の場所へ復元します。[更新・復帰手順と検証状況](RELEASE_CHECKLIST.md)

配布前に、[手動受入チェックリスト](ACCEPTANCE_CHECKLIST.md)のZIP取込ダイアログと、通し試験実行中の「停止」を確認してください。両方とも今回の統合版では実画面操作が未検証です。
