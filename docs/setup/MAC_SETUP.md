# MacからCanSat Labを使う

この経路は未実機検証です。macOSに直接ROSを導入せず、Ubuntu 26.04の仮想マシンを使用します。Apple Siliconはarm64、Intelはamd64のUbuntu Desktop ISOを選びます。ROS 2 Lyricalは両アーキテクチャを公式対象としますが、このプロジェクトのarm64依存関係、GUI、Gazebo、Zenohの組合せは未検証です。VMの3D描画と速度も保証できません。

1. macOSの「このMacについて」でチップを確認します。Apple Mシリーズはarm64、Intelはamd64です。作業を保存し、空き容量を確認します。[UTM公式](https://mac.getutm.app/)などの仮想化ソフトと、[Ubuntu公式](https://ubuntu.com/download)からUbuntu 26.04 Desktopの該当アーキテクチャのISOを入手します。arm64 Desktop ISOの提供場所が分からなければ公式のダウンロード案内で確認します。既存VMやディスクは変更・削除しません。
2. UTMで新規仮想マシンを作り、「仮想化」、Linuxを選び、取得したISOを起動イメージに指定します。CPU・メモリ・仮想ディスクを割り当てます。まず4 CPU、8 GBメモリ、60 GB以上の仮想ディスクを目安とし、Macの空き資源に合わせて調整してください。フル構成はより多くの容量と性能を必要とします。これは検証済みの最低要件ではありません。
3. VMを起動してUbuntuのインストーラーを進めます。インストール先は新しく作ったVMの仮想ディスクだけを選択し、macOSのディスクを選ばないでください。Ubuntuの通常ユーザー名とパスワードを設定し、インストール後は指示に従ってVMを再起動します。VMのUbuntu内で端末を開き、`cat /etc/os-release` が26.04、`uname -m` がApple Siliconでは `aarch64`、Intelでは `x86_64` と表示されることを確認します。

Ubuntuの端末が開いて26.04を確認できたら、[共通ガイドのGit導入・配布版の取得](TEAM_WORKFLOW.md#1-githubに接続して配布版を開く)へ進みます。作業フォルダーの作成とTest Labの導入は共通ガイドで行います。VMで描画が厳しい場合は[軽量構成](TEAM_QUICKSTART.md#軽量構成で開発する)を使えます。
