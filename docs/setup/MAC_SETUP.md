# MacからCanSat Labを使う

この経路は未実機検証です。macOSに直接ROSを導入せず、Ubuntu 26.04の仮想マシンを使用します。Apple Siliconはarm64、Intelはamd64のUbuntu Desktop ISOを選びます。ROS 2 Lyricalは両アーキテクチャを公式対象としますが、このプロジェクトのarm64依存関係、GUI、Gazebo、Zenohの組合せは未検証です。VMの3D描画と速度も保証できません。

1. 作業と空き容量を確認し、[UTM公式](https://mac.getutm.app/)などの仮想化ソフトと[Ubuntu公式ISO](https://ubuntu.com/download)を入手します。既存VMやディスクは変更・削除しません。
2. 新規VMを作成し、ホストと同じアーキテクチャのUbuntu 26.04 Desktop ISOを選択します。仮想化を選び、十分なCPU・メモリ・ディスクを割り当ててUbuntuを仮想ディスクにインストールします。ホストのディスクをインストール先に指定しないでください。VM内に通常ユーザーとsudoパスワードを作ります。
3. Ubuntu内の端末で次を実行します。GitHubのアクセス権・認証が求められる場合は班の方法に従ってください。

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/CanSat-INO/INO.git ~/INO
cd ~/INO
git switch -c feature/my-module
bash scripts/setup.sh
bash scripts/doctor.sh
bash tools/module_test_lab/launch_ino.sh
```

描画が遅い、Gazeboが起動しない場合は `bash scripts/setup.sh --light-dev` を使い、[担当別ガイド](TEAM_QUICKSTART.md)のC++ビルド、数値試験、CSV解析を使います。ROSによる仮想通信は軽量構成だけでは動かず、追加のROS・Zenohが必要です。GUIが開かない場合は同ガイドのCLIを使用します。通信エラーはネット接続とGitHub権限を確認し、sudoのパスワードはUbuntuユーザーのものを入力します。VMとホストの日時も確認してください。設定の変更・VM再起動は作業を保存した上で本人が行います。

参考：[ROS Lyrical対応環境](https://docs.ros.org/en/lyrical/Releases/Release-Lyrical-Luth.html)・[Gazebo JettyとROS](https://gazebosim.org/docs/jetty/ros_installation/)。個別パッケージのarm64提供可否はインストール時に `apt-cache policy パッケージ名` でも確認してください。
