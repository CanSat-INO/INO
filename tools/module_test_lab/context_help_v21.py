"""Offline contextual help for CanSat-lab."""

from PySide6.QtWidgets import (
    QDialog, QLabel, QPushButton, QTextBrowser, QVBoxLayout
)

GUIDES = {
    "ホーム": """【目的】
CanSat-labの各機能を選ぶ画面です。

【使い方】
1. 実施したい作業を選びます。
2. 必要に応じてカテゴリ・検索を使います。
3. 機能を開いて試験や解析を行います。""",

    "自律走行・降下・SIL": """【目的】
仮想環境で走行・降下・C++アダプターを試験します。

【3担当C++統合試験】
1. 仮想センサー単独モードを選択します。
2. 3担当C++統合試験を選択します。
3. SDKビルド先とROS_DOMAIN_IDを指定します。
4. 実時間の上限を設定して起動します。
5. ログを確認して停止します。

【注意】
READYや終了コード0はミッション成功を意味しません。
本番コードとCamera撮影は別途検証が必要です。""",

    "Gazebo カメラ試験": """【目的】
Gazebo内の仮想カメラを試験する画面です。

【使い方】
1. 試験条件を設定します。
2. カメラ試験を起動します。
3. 生成された画像やログを確認します。
4. 終了後、結果を記録します。

【注意】
画像生成と実機カメラの動作は区別してください。""",

    "PlatformIOコード検証": """【目的】
PlatformIOを使用したコードの検証を行います。

【使い方】
1. 対象プロジェクトを指定します。
2. ボードとビルド設定を確認します。
3. ビルド・検証を実行します。
4. エラーと実行ログを確認します。

【注意】
ビルド成功は実機動作の保証ではありません。""",

    "センサー実験・ログ解析": """【目的】
センサーCSVの確認と解析を行います。

【使い方】
1. CSVを選択します。
2. 列名・単位・欠損を確認します。
3. グラフや統計値を確認します。
4. 必要な結果を実験記録に残します。""",

    "実験記録・コード版管理（v16）": """【目的】
実験条件・担当者・コード版・結果を記録します。

【使い方】
1. 実験情報を入力します。
2. コード版、配線、観測結果を確認します。
3. 必要な添付ファイルを指定します。
4. 内容を確認して保存します。

【注意】
入力しただけでは保存完了にはなりません。""",

    "環境診断": """【目的】
CanSat-labの動作に必要な環境を確認します。

【使い方】
1. 診断を実行します。
2. PASS・WARN・FAILの表示を確認します。
3. 問題があれば依存環境を確認します。

【注意】
診断成功はGazeboの実行成功を保証しません。"""
}


from context_help_catalog_v21 import EXTRA_GUIDES
GUIDES.update(EXTRA_GUIDES)

GUIDES["リアルタイムモニター"] = """【目的】
テレメトリの数値・グラフを連続表示し、
受信データをローカルに記録します。

【現在の対応範囲】
・模擬データ
・ROS 2（Gazebo）のテレメトリ
・ローカル地上局WebSocket（読み取り専用）
・SQLite自動記録、CSV保存

【操作手順】
1. 使用するデータ入力方式を選びます。
2. 模擬データの場合は「模擬データ開始」を押します。
3. ROS 2の場合は「ROS 2受信開始」を使用します。
4. 地上局の場合はWS開始ボタンを使用します。
5. 高度・加速度・気圧・フェーズを確認します。
6. 使用した入力方式に対応する停止ボタンを押します。
7. 必要に応じて「CSV保存…」から保存します。

【記録】
最初のデータ受信時にSQLite自動記録を開始します。
画面に表示される保存先を確認してください。

【注意】
模擬データは実際のセンサー測定値ではありません。
ROS 2・地上局の利用には対応する環境が必要です。
USB・TWELITE実機との直接通信は未検証です。
CSV保存では既存ファイルを上書きしません。"""


def help_text(title):
    return GUIDES.get(
        title,
        f"【{title}】\\n"
        "この機能の詳細な操作ガイドは整備中です。\\n"
        "画面内の説明と既存マニュアルを確認してください。"
    )


def create_help_dialog(parent, title):
    dialog = QDialog(parent)
    dialog.setObjectName("contextHelpDialog")
    dialog.setWindowTitle(f"{title}｜操作ガイド")

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(8)

    heading = QLabel(f"{title} の使い方")
    heading.setWordWrap(True)

    heading_font = heading.font()
    heading_font.setPointSize(max(12, heading_font.pointSize()))
    heading_font.setBold(True)
    heading.setFont(heading_font)
    layout.addWidget(heading)

    viewer = QTextBrowser(dialog)
    viewer.setObjectName("contextHelpContent")
    viewer.setOpenExternalLinks(False)

    body_font = viewer.font()
    body_font.setPointSize(max(11, body_font.pointSize()))
    viewer.setFont(body_font)

    viewer.document().setDocumentMargin(12)
    viewer.setPlainText(help_text(title))
    layout.addWidget(viewer)

    close = QPushButton("閉じる", dialog)
    close.setMinimumHeight(36)
    close.clicked.connect(dialog.accept)
    layout.addWidget(close)

    # 画面サイズと本文量から適切な表示サイズを計算する
    screen = dialog.screen()
    if screen is not None:
        geometry = screen.availableGeometry()
        width = min(680, max(400, int(geometry.width() * 0.8)))
        height_limit = max(260, int(geometry.height() * 0.78))
    else:
        width = 680
        height_limit = 600

    # 計測用コピーなので表示中の本文レイアウトは変更しない
    measurement = viewer.document().clone()
    measurement.setTextWidth(max(300, width - 54))
    content_height = int(measurement.size().height())

    desired_height = max(290, content_height + 125)
    height = min(desired_height, height_limit)
    dialog.resize(width, height)

    return dialog


def show_context_help(parent, title):
    dialog = create_help_dialog(parent, title)
    dialog.exec()
