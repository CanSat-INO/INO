# 初めての編集・試験・提出

[スタートガイド](TEAM_START.md)から来た人は、いま必要な節だけを開いてください。

## 1. GitHubに接続して配布版を開く

Gitは変更履歴を管理する道具です。GitHubで班の招待を承認し、ブラウザーで [CanSat-INO/INO](https://github.com/CanSat-INO/INO) を開きます。見られない場合は自分のGitHubユーザー名を班長に伝えてください。

Ubuntuの端末で次を実行します。WindowsではWSLのUbuntuを開き、Macでは仮想マシンのUbuntuを開きます。`sudo` はUbuntuのパスワードを尋ねます。入力中の文字は表示されません。

```bash
sudo apt update
sudo apt install -y git gh
git --version
gh auth login --hostname github.com --git-protocol https --web
gh auth status
gh auth setup-git
```

ブラウザーが自動で開かないときは、端末に出るURLを手元のブラウザーに貼って認証します。認証後、`gh auth status` に自分のアカウントが出ることを確認します。

次のブロックを貼り付け、端末の質問に班から届いた40文字のSHAと自分の担当・名前を入力します。例は `drive-yamada` です。すでに `~/INO-team` がある場合は [別フォルダーで始める方法](TEAM_QUICKSTART.md#利用する版を選ぶ)を使います。

```bash
read -r -p '配布SHA（40文字）: ' release_sha
read -r -p '担当と名前（例 drive-yamada）: ' module_branch
if [[ "$release_sha" =~ ^[0-9a-f]{40}$ && "$module_branch" =~ ^[a-z0-9][a-z0-9-]+$ ]]; then
  git clone https://github.com/CanSat-INO/INO.git ~/INO-team &&
    cd ~/INO-team &&
    git switch -c "feature/$module_branch" "$release_sha" &&
    git rev-parse HEAD &&
    git status --short --branch
else
  echo 'SHAは小文字の16進数40文字、担当と名前は半角英数字とハイフンで入力してください。'
fi
```

`git rev-parse HEAD` の40文字が告知と一致し、次の行に `## feature/drive-yamada` のように出れば完了です。ブランチは自分の変更を積むための作業線です。SHAが見つからないときは値を確認し、いったん作成されたフォルダー内で `git fetch origin` してから `git switch -c feature/drive-yamada 正しいSHA` を実行します。

**次へ** [Test Labを入れて班のプロジェクトを開く](TEAM_START.md#1-作業環境を入れる初回だけ)の手順3へ戻ります。

## 2. 編集して再試験する

**準備** 同じフォルダーのTest Labで、自分の担当のPC試験を1回通します。

0. **編集先を記録します。** 配布SHAから担当ブランチを作ったフォルダーのUbuntu端末で `pwd`、`git rev-parse --show-toplevel`、`git branch --show-current` を実行します。表示されたリポジトリのルートと担当ブランチを控え、そのルートでLabを起動します。Windowsのバッチも同じルートのものを開きます。別のLabが開いていれば閉じます。
1. WindowsはWindows側にVS Codeを入れ、拡張機能画面でMicrosoftの「WSL」を追加します。Ubuntu端末で 控えたルートに移動して `code .` を実行し、VS Code左下にWSLが表示されることを確認します。MacはUbuntu VM内、LinuxはUbuntu内にVS Codeを入れ、「ファイル → フォルダーを開く」で控えたルート を選びます。[VS Codeの入手先](https://code.visualstudio.com/)
2. VS Codeの「端末 → 新しい端末」で再び `git rev-parse --show-toplevel` と `git branch --show-current` を実行し、控えと一致させます。移動する例は `cd "/home/yamada/INO-team-integrated"` です。次に左のエクスプローラーで `cansat/development/tests/` を展開し、担当の `main_smoke.cpp`、`camera_smoke.cpp`、`drive_smoke.cpp` のいずれかを開きます。`main()` の末尾にある `return 0;` は、試験プログラムの成功を表します。
3. 練習としてその1行だけを `return 1;` に変え、保存します。Test Labの「担当コードをビルド・試験」で同じ担当を選び、「ビルドしてPC試験を実行」を押します。ビルドはC++を実行できる形にする処理です。「試験失敗」とログの担当テスト名を確認します。
4. `return 0;` に戻して保存し、再試験します。「PC試験に合格しました。」が出て、Ubuntu端末の `git diff` に練習の変更が出なければ完了です。結果が変わらない場合は保存先と起動したLabのフォルダーを確かめます。

**次へ** [Main](../development/MAIN_GUIDE.md)・[Camera](../development/CAMERA_GUIDE.md)・[Drive](../development/DRIVE_GUIDE.md)の担当ページへ進みます。

## 3. 変更をGitHubに提出する

担当のPC試験を通し、Ubuntu端末で `git status --short --branch` と `git diff` を確認します。編集したファイルだけをコミット（履歴の1件）に入れます。次はMainの例です。ファイル名とメッセージを自分の変更に合わせてください。

```bash
git add cansat/development/src/MainScaffold.cpp cansat/development/tests/main_smoke.cpp
git diff --cached
git commit -m "通常降下の落下判定を追加"
git push -u origin HEAD
```

作者情報が未設定というエラーが出たら、VS Codeの端末で `git config user.name "自分の名前"` と `git config user.email "GitHubで使うメール"` を実行してコミットを再試行します。権限エラーはGitHubの班への参加と `gh auth status` を確認します。

GitHubで「Compare & pull request」を押し、向き先を `main`、比較元を自分の担当ブランチにします。PRはレビュー依頼です。本文に配布SHA、変更内容、入力・期待・観測、試験環境とログを添えます。作成後に出るPRリンクを班に共有できれば完了です。

**困ったら** [Test Labのトラブルシューティング](TROUBLESHOOTING.md)を見て、解決しなければコマンド・最初のエラー・配布SHAをシミュレーション担当へ送ります。
