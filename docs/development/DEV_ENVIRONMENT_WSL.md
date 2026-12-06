# CanSat-lab 開発・テスト環境（WSL2）

## 目的

通常利用版と開発版を分離し、班員の実験記録や
プロジェクトへの影響を抑えながら機能開発を行う。

## 環境構成

| 項目 | 通常利用版 | 開発版 |
|---|---|---|
| 起動コマンド | cansat-lab | cansat-lab-test |
| ソース | ~/INO-cansat-lab | ~/INO-cansat-lab-test |
| Python | 専用.venv | 専用.venv |
| HOME | 通常のHOME | ~/cansat-lab-test-home |
| データ | 本番データ | テスト専用データ |

## 対応環境

- Windows / WSL2 / Ubuntu
- Python3およびvenv
- WSLgによるGUI表示
- unshareによるネットワーク分離
- Qtの実行に必要なシステムライブラリ

Macへの導入は別途検証する。

## 初回導入

本マニュアルとセットアップスクリプトが
mainに統合された後、以下を実行する。

通常利用版のフォルダでは実行しない。
既存の開発フォルダは上書きしない。

    git clone https://github.com/CanSat-INO/INO.git \
        ~/INO-cansat-lab-test

    cd ~/INO-cansat-lab-test

    git switch -c feature/lab-my-task

    bash scripts/setup_lab_dev_wsl.sh

## 起動方法

通常利用版:

    cansat-lab

開発版:

    cansat-lab-test

開発環境の診断:

    cansat-lab-test --diagnose

PATHに起動コマンドがない場合:

    ~/.local/bin/cansat-lab-test

## 開発時のルール

1. 機能ごとにfeatureブランチを使用する。
2. mainを直接編集しない。
3. テストには架空のデータを使用する。
4. 変更した機能をローカルで確認する。
5. Pull RequestとCIを利用する。
6. 検証済みの変更のみmainへ統合する。
7. 正式配布はリリース管理を通じて行う。

## GitHubへの誤送信防止

開発環境ではoriginへの通常pushを制限する。
コード提出には別途定める提出手順を使用する。

実験記録、認証情報、個人情報、ローカル設定、
非公開データを公開リポジトリに含めない。

## テスト環境の制約

- 開発版の外部通信は原則制限する。
- GitHubへの実通信試験は別途検証する。
- ROS 2、Gazebo、WebSocket連携は追加検証が必要。
- 日本語入力の互換性は追加検証が必要。
- Macへの対応は未検証。
- HOME分離は完全なファイルアクセス隔離ではない。
- ネットワーク分離は完全なサンドボックスではない。

## 確認済みの項目

- 開発版GUIの起動・終了
- プロジェクト一覧の分離
- 実験記録の保存・読み込み
- 模擬テレメトリのSQLite記録
- Qt設定の分離
- 同一WSL2上の新規環境へのセットアップ
- 再セットアップ時のデータ維持
- 通常利用版の維持

## 長期運用

通常利用版と開発版を分離した状態を維持する。
既存CIを活用し、必要な自動テストを追加する。
正式リリースと自動アップデートを整備する。
開発担当者の交代時にも本手順を引き継ぐ。
