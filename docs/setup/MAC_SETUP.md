# MacからCanSat Labを使う

この経路は未実機検証です。macOSに直接ROSを導入せず、Ubuntu 26.04の仮想マシンを使用します。Apple Siliconはarm64、Intelはamd64のUbuntu Desktop ISOを選びます。ROS 2 Lyricalは両アーキテクチャを公式対象としますが、このプロジェクトのarm64依存関係、GUI、Gazebo、Zenohの組合せは未検証です。VMの3D描画と速度も保証できません。

1. macOSの「このMacについて」でチップを確認します。Apple Mシリーズはarm64、Intelはamd64です。作業を保存し、空き容量を確認します。[UTM公式](https://mac.getutm.app/)などの仮想化ソフトと、[Ubuntu公式](https://ubuntu.com/download)からUbuntu 26.04 Desktopの該当アーキテクチャのISOを入手します。arm64 Desktop ISOの提供場所が分からなければ公式のダウンロード案内で確認します。既存VMやディスクは変更・削除しません。
2. UTMで新規仮想マシンを作り、「仮想化」、Linuxを選び、取得したISOを起動イメージに指定します。CPU・メモリ・仮想ディスクを割り当てます。まず4 CPU、8 GBメモリ、60 GB以上の仮想ディスクを目安とし、Macの空き資源に合わせて調整してください。フル構成はより多くの容量と性能を必要とします。これは検証済みの最低要件ではありません。
3. VMを起動してUbuntuのインストーラーを進めます。インストール先は新しく作ったVMの仮想ディスクだけを選択し、macOSのディスクを選ばないでください。Ubuntuの通常ユーザー名とパスワードを設定し、インストール後は指示に従ってVMを再起動します。VMのUbuntu内で端末を開き、`cat /etc/os-release` が26.04、`uname -m` がApple Siliconでは `aarch64`、Intelでは `x86_64` と表示されることを確認します。
4. Ubuntu内の端末で次を実行します。`sudo` が求めるのは手順3で設定したUbuntuのパスワードです（入力中は文字が表示されません）。GitHubのアクセス権・認証が求められる場合は班の方法に従ってください。`~/INO` が既にある場合は上書きせず別の新しいパスを選びます。

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/CanSat-INO/INO.git ~/INO
cd ~/INO
git switch --detach ed8e00557cccc46ef6dccdeaa3b931c413157445
git rev-parse HEAD  # ed8e00557cccc46ef6dccdeaa3b931c413157445 と照合
git switch -c feature/my-module
bash scripts/setup.sh
bash scripts/doctor.sh
bash tools/module_test_lab/launch_ino.sh
```

描画が遅い、Gazeboが起動しない場合は `bash scripts/setup.sh --light-dev` を使い、[担当別ガイド](TEAM_QUICKSTART.md)のC++ビルド、数値試験、CSV解析を使います。ROSによる仮想通信は軽量構成だけでは動かず、追加のROS・Zenohが必要です。GUIが開かない場合は同ガイドのCLIを使用します。通信エラーはネット接続とGitHub権限を確認し、sudoのパスワードはUbuntuユーザーのものを入力します。VMとホストの日時も確認してください。設定の変更・VM再起動は作業を保存した上で本人が行います。

上のSHAは今回の実行版です。配布資料の更新はこのSHAより後のため、最新資料と合わせて利用してください。

軽量構成を選ぶ場合、上の `bash scripts/setup.sh` と `bash scripts/doctor.sh` をそれぞれ `bash scripts/setup.sh --light-dev`、`bash scripts/doctor.sh --light-dev` に置き換えます。Lab内の仮想通信v18は利用できますが、ROS経由の外部通信は対象外です。

参考：[ROS Lyrical対応環境](https://docs.ros.org/en/lyrical/Releases/Release-Lyrical-Luth.html)・[Gazebo JettyとROS](https://gazebosim.org/docs/jetty/ros_installation/)。個別パッケージのarm64提供可否はインストール時に `apt-cache policy パッケージ名` でも確認してください。
