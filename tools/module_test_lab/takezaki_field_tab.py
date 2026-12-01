"""Module Test Lab entry point for local Takezaki simulation."""
from pathlib import Path
from datetime import datetime
import uuid
import os
import signal

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices
import project_store
from simulation_runs import mark_run, filter_rows
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)


class TakezakiFieldTab(QWidget):
    def __init__(self):
        super().__init__()
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel('竹崎フィールドで手動運転・約30 m投下・左右カメラを確認'))
        self.path=QLineEdit(os.environ.get('TAKEZAKI_3DWEB',str(Path('/mnt/c/Users')/Path.home().name/'WASA/3DWeb')))
        layout.addWidget(self.path)
        self.mode=QComboBox()
        self.mode.addItem('着地点から手動運転','drive')
        self.mode.addItem('クレーン昇降・遠隔投下','drop')
        self.mode.addItem('INO実コードSIL・放出から走行','sil')
        layout.addWidget(self.mode)
        self.adapter=QLineEdit()
        self.adapter.setPlaceholderText('INOのSILホストC++アダプター (.cpp) の絶対パス')
        layout.addWidget(self.adapter)
        self.sil_output=None
        self.run_folder=None
        self.crane=QProcess(self)
        self.crane.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.crane.readyReadStandardOutput.connect(self.read_crane_log)
        self.rviz=QCheckBox('RViz2で左右の車載映像を表示')
        self.rviz.setChecked(True)
        layout.addWidget(self.rviz)
        start=QPushButton('起動')
        start.clicked.connect(self.start)
        stop=QPushButton('終了')
        stop.clicked.connect(self.stop)
        row=QHBoxLayout()
        row.addWidget(start)
        row.addWidget(stop)
        layout.addLayout(row)
        self.controls=QHBoxLayout()
        self.buttons={}
        for title,key in [('前進','w'),('後退','s'),('左旋回','a'),('右旋回','d'),
                          ('停止','stop'),('約30 mへ上げる','raise'),('投下','release')]:
            button=QPushButton(title)
            self.buttons[key]=button
            self.controls.addWidget(button)
            if key in ('w','s','a','d'):
                button.pressed.connect(lambda command=key:self.send(command))
                button.released.connect(lambda:self.send('stop'))
            else:
                button.clicked.connect(lambda checked=False,command=key:self.send(command))
        layout.addLayout(self.controls)
        self.history_scope=QComboBox()
        self.history_scope.addItem('現在のプロジェクト',False)
        self.history_scope.addItem('全プロジェクト・未分類',True)
        self.history_scope.currentIndexChanged.connect(self.refresh_history)
        self.history=QComboBox()
        history_row=QHBoxLayout()
        history_row.addWidget(self.history_scope)
        history_row.addWidget(self.history,1)
        history_open=QPushButton('結果フォルダーを開く')
        history_open.clicked.connect(self.open_history)
        history_row.addWidget(history_open)
        layout.addLayout(history_row)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(600)
        layout.addWidget(self.log)
        self.process=QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_log)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.show_error)
        self.path.editingFinished.connect(self.refresh_history)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.refresh_history()
        self.refresh()

    def active(self):
        return self.process.state()!=QProcess.ProcessState.NotRunning

    def refresh(self,*_):
        for key,button in self.buttons.items():
            button.setEnabled(self.active() and ((self.mode.currentData() in ('drop','sil'))==(key in ('raise','release'))))
        self.mode.setEnabled(not self.active())
        self.path.setEnabled(not self.active())
        self.adapter.setVisible(self.mode.currentData()=='sil')
        self.adapter.setEnabled(not self.active())
        self.rviz.setVisible(self.mode.currentData()!='sil')

    def start(self):
        if self.active():
            return
        project=Path(self.path.text()).expanduser()
        mode=self.mode.currentData()
        script=Path(__file__).resolve().parents[1]/'takezaki_sim'/('run_takezaki_sil.py' if mode=='sil' else 'run_takezaki_lab.py')
        if not script.is_file():
            self.log.appendPlainText(f'竹崎の起動ファイルが見つかりません: {script}')
            return
        if not (project/'gazebo-world/outputs/takezaki-manual-v12/crane_drop.sdf').is_file():
            self.log.appendPlainText(f'竹崎フィールドの生成済みデータが見つかりません: {project}')
            return
        args=self.command(script)
        if mode=='sil':
            adapter=Path(self.adapter.text()).expanduser()
            if not adapter.is_file() or adapter.suffix!='.cpp':
                self.log.appendPlainText('実コードを呼ぶSIL用の.cppアダプターを指定してください。')
                return
        self.run_folder=self.history_root()/('takezaki-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
        try:
            self.run_folder.mkdir(parents=True)
            mark_run(self.run_folder, 'takezaki-'+mode)
        except OSError as error:
            self.log.appendPlainText(str(error))
            return
        if mode=='sil':
            self.sil_output=self.run_folder/'sil'
            args+=['run','--field-root',str(project),'--controller-source',str(adapter.resolve()),'--out',str(self.sil_output)]
        else:
            self.sil_output=None
            args.extend([mode,'--field-root',str(project)])
        if mode!='sil' and not self.rviz.isChecked():
            args.append('--no-rviz')
        self.process.setProperty('stopRequested',False)
        self.process.start('bash',args)
        self.refresh()

    def send(self,command):
        if self.active():
            if self.mode.currentData()=='sil':
                if command in ('raise','release') and self.crane.state()==QProcess.ProcessState.NotRunning:
                    script=Path(__file__).resolve().parents[1]/'takezaki_sim/run_takezaki_sil.py'
                    self.crane.start('bash',self.command(script)+[command,'--out',str(self.sil_output)])
            else:
                self.process.write((command+'\n').encode())

    def stop(self):
        if self.active() and not self.process.property('stopRequested'):
            self.process.setProperty('stopRequested',True)
            if self.mode.currentData()=='sil':
                pid=self.process.processId()
                if pid:
                    try:
                        os.kill(pid,signal.SIGINT)
                    except ProcessLookupError:
                        pass
            else:
                self.send('quit')

    def command(self,script):
        return ['-c','source /opt/ros/lyrical/setup.bash && exec python3 "$@"',
                'takezaki',str(script)]

    def read_crane_log(self):
        self.log.appendPlainText(bytes(self.crane.readAllStandardOutput()).decode(errors='replace').rstrip())

    def read_log(self):
        data=bytes(self.process.readAllStandardOutput())
        self.log.appendPlainText(data.decode(errors='replace').rstrip())
        if self.run_folder and data:
            try:
                with (self.run_folder/'controller.log').open('ab') as stream:
                    stream.write(data)
            except OSError as error:
                self.log.appendPlainText(str(error))

    @staticmethod
    def history_root():
        return project_store.base_dir()/'simulation-runs'/'takezaki'

    def refresh_history(self):
        self.history.clear()
        legacy=Path(self.path.text()).expanduser()/'gazebo-world'/'outputs'
        rows=[{'folder':str(path)} for path in self.history_root().glob('takezaki-*') if path.is_dir()]
        rows.extend({'folder':str(path)} for path in legacy.glob('takezaki-sil-*') if path.is_dir())
        for row in filter_rows(sorted(rows,key=lambda row: row['folder'],reverse=True),self.history_scope.currentData()):
            folder=Path(row['folder'])
            self.history.addItem(f"{folder.name} ｜ {row['project_id'] or '未分類'}", str(folder))

    def open_history(self):
        if self.history.currentData():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.history.currentData()))

    def finished(self, *_):
        self.read_log()
        self.refresh()
        self.refresh_history()

    def show_error(self,*_):
        self.log.appendPlainText(self.process.errorString())
        self.refresh()
