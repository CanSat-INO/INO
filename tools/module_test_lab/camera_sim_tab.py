"""Camera experiment panel; ROS runs in owned processes outside the Qt venv."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime
import json
import math
import os
import re
from pathlib import Path
from subprocess import TimeoutExpired
import signal
import sys
import time
import uuid
from PySide6.QtCore import QEvent,QProcess,QProcessEnvironment,QTimer,QUrl,Qt
from PySide6.QtGui import QDesktopServices,QPainter,QColor
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,
    QPushButton,QDoubleSpinBox,QSpinBox,QComboBox,QGroupBox,QPlainTextEdit,
    QFileDialog,QMessageBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QLineEdit,QCheckBox,QTabWidget)
from simulation_runs import mark_run, filter_rows
from camera_bridge import PACKAGE,load_config,save_config,read_json,list_results,results_csv,ros_environment


class ComparisonBars(QWidget):
    """Bar chart of measured values; absent data has no bar."""
    def __init__(self,parent=None):
        super().__init__(parent);self.rows=[];self.metric_key='rmse_m';self.setMinimumHeight(150)

    def paintEvent(self,_event):
        painter=QPainter(self);painter.fillRect(self.rect(),QColor('#f5f7fa'))
        points=[]
        for row in self.rows:
            value=row.get(self.metric_key)
            if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and value>=0:
                points.append((row['name'],float(value)))
        if not points:
            painter.drawText(12,25,'表示できる評価値がありません。');return
        points=points[:20];maximum=max(value for _,value in points) or 1.
        bar_width=max(1,(self.width()-40)/len(points));height=max(1,self.height()-50)
        for index,(name,value) in enumerate(points):
            x=20+index*bar_width;bar_height=value/maximum*height
            painter.fillRect(int(x),int(10+height-bar_height),max(1,int(bar_width-4)),max(1,int(bar_height)),QColor('#3679d8'))
            painter.drawText(int(x),int(self.height()-15),str(index+1))
        painter.drawText(12,15,f'最大 {maximum:.4g} · 表の順に最大20件')


class CameraSimTab(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.config=None;self.runtime=None;self.process=None;self.stopping=False;self.replaying=False;self.rows=[];self.log_file=None
        self.started_at = None
        layout=QVBoxLayout(self)
        heading=QLabel('Gazebo カメラ試験'); heading.setStyleSheet('font-size:18px;font-weight:bold;');layout.addWidget(heading)
        note=QLabel('Gazeboの左右画像・撮影方式・ステレオSLAMを試します。仮想CAN・本番ファームウェアとは独立した試験です。設定は実行ごとに保存します。')
        note.setWordWrap(True);layout.addWidget(note)
        self.sections = QTabWidget()
        setup_page = QWidget()
        setup_layout = QVBoxLayout(setup_page)
        self.sections.addTab(setup_page, '試験条件')
        layout.addWidget(self.sections, 1)
        settings = QTabWidget()
        basic = QWidget()
        advanced = QWidget()
        basic_form = QFormLayout(basic)
        outer = QHBoxLayout(advanced)
        forms = [QFormLayout(), QFormLayout()]
        for form in forms:
            outer.addLayout(form)
        settings.addTab(basic, '基本条件')
        settings.addTab(advanced, '詳細設定')
        self.fields={}
        specs=[('camera','baseline_m','左右間隔 (m)',.01,.4,3),('camera','height_m','地上高 (m)',.02,1,3),
               ('camera','pitch_down_deg','下向き角度 (度)',-45,75,1),('camera','hfov_deg','水平画角 (度)',30,140,1),
               ('camera','width','横解像度',160,1920,0),('camera','height','縦解像度',120,1080,0),
               ('camera','fps','画像更新 (Hz)',1,30,1),('capture','period_s','撮影周期 (秒)',.01,60,2),
               ('capture','skew_s','左右の時間差 (秒)',0,10,2),('capture','settle_s','停止待機 (秒)',0,60,2),
               ('camera','forward_m','前方位置 (m)',-.5,.5,3),('camera','yaw_deg','Yaw (度)',-180,180,1),
               ('camera','roll_deg','Roll (度)',-45,45,1),('camera','toe_in_deg','Toe-in (度)',-30,30,1),
               ('camera','left_pitch_delta_deg','左Pitch誤差 (度)',-30,30,1),('camera','right_pitch_delta_deg','右Pitch誤差 (度)',-30,30,1),
               ('camera','right_height_delta_m','右高さ誤差 (m)',-.5,.5,3),('camera','right_forward_delta_m','右前後誤差 (m)',-.5,.5,3),
               ('capture','jpeg_quality','JPEG品質',1,100,0),('capture','acquisition_s','取得時間 (秒)',0,60,2),
               ('capture','transmission_s','転送時間 (秒)',0,60,2),('capture','drop_probability','画像欠落率',0,.99,2),
               ('capture','seed','撮影Seed',0,2147483647,0),('world','seed','地形Seed',0,2147483647,0),
               ('world','grass_height_m','草高さ (m)',0,.2,3),('world','grass_density','草密度',100,100000,0),
               ('test','speed_mps','速度 (m/s)',.001,.5,3),('test','step_m','移動距離 (m)',.001,1.5,3),
               ('test','turn_deg','旋回角 (度)',-180,180,1),('test','turn_rate_degps','旋回速度 (度/秒)',.1,30,1),
               ('test','stop_s','停止時間 (秒)',0,60,2),('test','repeats','繰り返し',1,10,0)]
        for index,(section,key,label,low,high,decimals) in enumerate(specs):
            field=QDoubleSpinBox() if decimals else QSpinBox()
            if decimals:field.setDecimals(decimals);field.setSingleStep(10**(-decimals))
            field.setRange(low,high)
            field.setMaximumWidth(150)
            basic_keys = ('baseline_m', 'height_m', 'pitch_down_deg', 'step_m', 'stop_s', 'repeats')
            form = basic_form if key in basic_keys else forms[index % 2]
            form.addRow(label, field)
            self.fields[(section,key)] = field
        self.combos={}
        for section,key,label,values in [('capture','mode','撮影方式',[('連続','continuous'),('停止後同時','stop'),('停止後順次','sequential')]),
                                        ('world','surface','地面',[('草地（緑）','grass_green'),('草地（乾燥）','grass_dry'),('低模様','low_texture'),('試験フィールド','lab')]),
                                        ('test','route','走行経路',[('ジグザグ','zigzag'),('往復','return')]),
                                        ('robot','shape','機体形状',[('展開後CAD','deployed'),('展開前CAD','folded'),('簡易形状','simple')])]:
            field=QComboBox()
            for title,value in values:field.addItem(title,value)
            form = basic_form if section == 'capture' else forms[len(self.combos) % 2]
            form.addRow(label,field)
            self.combos[(section,key)]=field
        self.obstacles={}
        for key,label in [('cones','コーン座標 JSON'),('boxes','箱の座標・寸法 JSON')]:
            field=QPlainTextEdit();field.setMaximumHeight(65)
            forms[0].addRow(label,field);self.obstacles[key]=field
        self.timeout_minutes=QSpinBox();self.timeout_minutes.setRange(1,120);self.timeout_minutes.setValue(10)
        forms[1].addRow('自動試験の上限 (分)',self.timeout_minutes)
        self.max_disparity=QSpinBox();self.max_disparity.setRange(16,512);self.max_disparity.setSingleStep(16);self.max_disparity.setValue(128)
        forms[1].addRow('Stereo/MaxDisparity (px)',self.max_disparity)
        setup_layout.addWidget(settings)
        buttons=QHBoxLayout();self.config_buttons=[]
        for title,fn in [('初期設定を読込',self.reset),('設定ファイル読込',self.open_config),('設定JSON保存',self.export_config)]:
            b=QPushButton(title);b.clicked.connect(fn);buttons.addWidget(b);self.config_buttons.append(b)
        for title, height, pitch, baseline in [('候補A', .18, 30., .04), ('候補B', .12, 15., .08)]:
            button=QPushButton(title)
            button.clicked.connect(lambda _checked=False, h=height, p=pitch, b=baseline:self.apply_preset(h,p,b))
            buttons.addWidget(button);self.config_buttons.append(button)
        setup_layout.addLayout(buttons)
        actions=QHBoxLayout();self.start_button=QPushButton('手動走行・観察');self.start_button.clicked.connect(lambda:self.start(False))
        self.test_button=QPushButton('自動走行・撮影を開始');self.test_button.clicked.connect(lambda:self.start(True))
        self.stop_button=QPushButton('停止');self.stop_button.clicked.connect(self.stop);self.stop_button.setEnabled(False)
        for b in (self.start_button,self.test_button,self.stop_button):actions.addWidget(b)
        self.live_view = QCheckBox('自動試験を Gazebo・RViz で表示')
        self.live_view.setChecked(bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')))
        actions.insertWidget(1, self.live_view)
        layout.insertLayout(2, actions)
        comparison=QGroupBox('条件比較');comparison_layout=QVBoxLayout(comparison)
        self.comparison_settings = QTabWidget()
        comparison_layout.addWidget(self.comparison_settings)
        values_page = QWidget()
        values_form = QFormLayout(values_page)
        self.comparison_fields = {}
        for key, label, default in (
            ('camera.baseline_m', '左右間隔 (m)', '0.04, 0.08'),
            ('camera.pitch_down_deg', '下向き角度 (度)', '15, 30'),
            ('camera.height_m', '地上高 (m)', ''),
            ('camera.width', '横解像度 (px)', ''),
            ('camera.height', '縦解像度 (px)', ''),
        ):
            field = QLineEdit(default)
            field.setPlaceholderText('カンマ区切り · 空欄なら基本条件を使用')
            field.setMaximumWidth(370)
            field.textChanged.connect(self.update_case_count)
            values_form.addRow(label, field)
            self.comparison_fields[key] = field
        self.comparison_settings.addTab(values_page, '比較する値')
        self.matrix = QPlainTextEdit('{"camera.baseline_m": [0.04, 0.08], "camera.pitch_down_deg": [15, 30]}')
        self.matrix.setMaximumHeight(100)
        self.comparison_settings.addTab(self.matrix, '詳細 JSON')
        self.comparison_settings.currentChanged.connect(self.update_case_count)
        row=QHBoxLayout();self.compare_mode=QComboBox()
        self.compare_mode.addItem('全組み合わせ','grid');self.compare_mode.addItem('一因子','one-factor')
        self.case_count=QLabel();self.matrix.textChanged.connect(self.update_case_count)
        self.compare_mode.currentIndexChanged.connect(self.update_case_count)
        row.addWidget(self.compare_mode);row.addWidget(self.case_count)
        self.compare_button=QPushButton('比較試験を実行');self.compare_button.clicked.connect(self.start_comparison)
        row.addWidget(self.compare_button);comparison_layout.addLayout(row);self.sections.addTab(comparison, '条件比較')
        self.update_case_count()
        self.manual_lease = None
        self.manual_direction = None
        self.jog_timer = QTimer(self)
        self.jog_timer.setInterval(50)
        self.jog_timer.timeout.connect(self.refresh_jog)
        self.manual_buttons = {}
        self.manual_panel = QWidget(self)
        jog_layout = QHBoxLayout(self.manual_panel)
        jog_layout.setContentsMargins(0, 0, 0, 0)
        jog_layout.addWidget(QLabel("押している間だけ走行"))
        for direction, label in (("left", "左旋回"), ("forward", "前進"),
                                 ("reverse", "後退"), ("right", "右旋回")):
            button = QPushButton(label)
            button.setAutoRepeat(False)
            button.installEventFilter(self)
            button.pressed.connect(lambda value=direction: self.begin_jog(value))
            button.released.connect(self.end_jog)
            self.manual_buttons[direction] = button
            jog_layout.addWidget(button)
        layout.insertWidget(3, self.manual_panel)
        self.manual_panel.hide()
        hint=QLabel('「手動走行・観察」で Lab 内の走行ボタンを使えます。別起動の Gazebo で手動操作する場合は camera-teleop.bat を使います。走行・描画にはWSLgが必要です。')
        hint.setWordWrap(True);setup_layout.addWidget(hint);setup_layout.addStretch()
        self.status=QLabel('初期設定を読み込んでください。');self.status.setWordWrap(True);layout.insertWidget(3, self.status)
        results_page = QWidget()
        results_layout = QVBoxLayout(results_page)
        self.results_index = self.sections.addTab(results_page, '結果・点群')
        self.table=QTableWidget(0,12);self.table.setHorizontalHeaderLabels(['実行','方式','状況','変更条件','撮影ペア','有効姿勢','追跡有効率','位置RMSE (m)','地面セル面積 (m²)','点群数','最終姿勢の古さ (秒)','プロジェクト'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        results_layout.addWidget(self.table, 1)
        chart_row=QHBoxLayout();chart_row.addWidget(QLabel('比較グラフ'))
        self.chart_metric=QComboBox()
        for label,key in [('位置RMSE (m)','rmse_m'),('地面セル面積 (m²)','ground_area_m2'),('点群数','cloud_points'),('撮影数','pairs'),('追跡有効率','fraction'),('最終姿勢の古さ (秒)','pose_age_s')]:self.chart_metric.addItem(label,key)
        self.chart_metric.currentIndexChanged.connect(self.update_chart);chart_row.addWidget(self.chart_metric);results_layout.addLayout(chart_row)
        self.chart=ComparisonBars();results_layout.addWidget(self.chart)
        self.table.horizontalHeader().sortIndicatorChanged.connect(self.update_chart)
        metrics_note=QLabel('地面セル面積は点群が存在した範囲の指標です。位置RMSEはオドメトリの値です。');metrics_note.setWordWrap(True);results_layout.addWidget(metrics_note)
        history=QHBoxLayout()
        self.all_results=QComboBox()
        self.all_results.addItem('現在のプロジェクト',False)
        self.all_results.addItem('全プロジェクト・未分類',True)
        self.all_results.currentIndexChanged.connect(self.refresh)
        history.addWidget(self.all_results)
        self.result_filter=QLineEdit();self.result_filter.setPlaceholderText('実行名・方式・状態・条件で絞り込み')
        self.result_filter.textChanged.connect(self.refresh);history.addWidget(self.result_filter)
        for title,fn in [('結果一覧を更新',self.refresh),('選択結果を開く',self.open_result),('保存点群を表示',self.replay_result),('比較CSV保存',self.export_results)]:
            b=QPushButton(title);b.clicked.connect(fn);history.addWidget(b)
        results_layout.addLayout(history)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(600)
        self.log_index = self.sections.addTab(self.log, '実行ログ')
        self.timer=QTimer(self);self.timer.setInterval(1000);self.timer.timeout.connect(self.poll);self.timer.start()
        self.refresh()
        self.environment_ready = (
            sys.platform == 'linux' and (PACKAGE / 'scripts/start.sh').is_file()
            and any(Path(f'/opt/ros/{distro}/setup.bash').is_file() for distro in ('jazzy', 'lyrical'))
        )
        if sys.platform == 'linux':
            try:
                self.apply_config(load_config())
            except (OSError, ValueError, RuntimeError, TimeoutExpired) as error:
                self.status.setText(f'初期設定を読み込めません。設定読込または環境診断を確認してください。 {error}')
        self.update_run_actions()
        if not self.environment_ready:
            message = 'ROS 環境が必要です。setup-simulation.bat または bash scripts/setup.sh を実行してください。'
            self.status.setText(message)
            for button in (self.start_button, self.test_button, self.compare_button):
                button.setToolTip(message)

    def update_run_actions(self):
        ready = self.environment_ready and self.config is not None and not self.active()
        for button in (self.start_button, self.test_button, self.compare_button):
            button.setEnabled(ready)

    def active(self):
        return self.process is not None and self.process.state()!=QProcess.NotRunning

    def apply_config(self,config):
        self.config=deepcopy(config)
        for (section,key),field in self.fields.items():field.setValue(config[section][key])
        for (section,key),field in self.combos.items():field.setCurrentIndex(field.findData(config[section][key]))
        self.max_disparity.setValue(config['stereo']['max_disparity'])
        for key,field in self.obstacles.items():field.setPlainText(json.dumps(config['world'][key],ensure_ascii=False))
        self.update_run_actions()
        self.status.setText('撮影方式を選び、自動試験または手動観察を開始できます。実行条件は結果と一緒に保存されます。' if self.environment_ready else '設定を読み込みました。実行には ROS 環境が必要です。')

    def collect(self):
        if self.config is None:raise ValueError('先に初期設定を読み込んでください。')
        config=deepcopy(self.config)
        config['stereo']['max_disparity']=self.max_disparity.value()
        for (section,key),field in self.fields.items():config[section][key]=field.value()
        for (section,key),field in self.combos.items():config[section][key]=field.currentData()
        for key,field in self.obstacles.items():
            try:config['world'][key]=json.loads(field.toPlainText())
            except json.JSONDecodeError as error:raise ValueError(f'{key} のJSONが不正です: {error.msg}') from error
        return config

    def apply_preset(self,height,pitch,baseline):
        if self.config is None:self.reset()
        if self.config is None:return
        for key,value in {'height_m':height,'pitch_down_deg':pitch,'baseline_m':baseline,'forward_m':.08,
                          'width':640,'height':480,'fps':10.,'hfov_deg':90.}.items():
            self.fields[('camera',key)].setValue(value)
        self.fields[('capture','jpeg_quality')].setValue(95)
        self.fields[('test','speed_mps')].setValue(.04)

    def reset(self):
        try:self.apply_config(load_config())
        except Exception as e:self.error(e)

    def open_config(self):
        path,_=QFileDialog.getOpenFileName(self,'カメラ設定',str(PACKAGE/'config'),'設定 (*.yaml *.yml *.json)')
        if path:
            try:self.apply_config(load_config(path))
            except Exception as e:self.error(e)

    def export_config(self):
        path,_=QFileDialog.getSaveFileName(self,'カメラ設定JSON','camera-config.json','JSON (*.json)')
        if path:
            try:Path(path).write_text(json.dumps(self.collect(),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
            except Exception as e:self.error(e)

    def comparison_matrix(self):
        if self.comparison_settings.currentIndex() == 0:
            values = {}
            for key, field in self.comparison_fields.items():
                raw = field.text().strip()
                if raw:
                    convert = int if key.rsplit('.', 1)[-1] in ('width', 'height') else float
                    values[key] = [convert(part.strip()) for part in raw.split(',')]
        else:
            values = json.loads(self.matrix.toPlainText())
        if not isinstance(values, dict) or not values or not all(isinstance(v, list) and v for v in values.values()):
            raise ValueError('比較条件は項目名と値の配列で指定してください。')
        lengths = [len(value) for value in values.values()]
        count = math.prod(lengths) if self.compare_mode.currentData() == 'grid' else sum(lengths)
        if count > 128:
            raise ValueError('比較ケースは128件以下にしてください。')
        return values, count

    def update_case_count(self, *_):
        try:
            _, count = self.comparison_matrix()
            self.case_count.setText(f'{count} ケース')
        except (ValueError, TypeError):
            self.case_count.setText('比較条件を確認してください（最大128ケース）')

    def start_comparison(self):
        if self.active() or not self.environment_ready:return
        try:
            matrix, _ = self.comparison_matrix()
            folder=PACKAGE/'logs'/('lab-compare-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
            config_path,_=save_config(self.collect(),folder)
            mark_run(folder,'stereo-comparison')
            self.runtime=folder;self.replaying=True;self.stopping=False
            args=[str(PACKAGE/'scripts/compare_custom.sh'),'--config',str(config_path),
                  '--matrix',json.dumps(matrix,ensure_ascii=False),'--mode',self.compare_mode.currentData(),
                  '--out',str(folder/'comparison'),'--wall-timeout',str(self.timeout_minutes.value()*60)]
            proc=QProcess(self);self.process=proc;env=QProcessEnvironment()
            for key,value in ros_environment().items():env.insert(key,value)
            proc.setProcessEnvironment(env);proc.setWorkingDirectory(str(PACKAGE))
            proc.setProcessChannelMode(QProcess.MergedChannels);proc.readyReadStandardOutput.connect(self.output)
            proc.finished.connect(self.finished);proc.errorOccurred.connect(self.process_error)
            self.log_file=(folder/'controller.log').open('w',encoding='utf-8')
            self.log.clear();self.status.setText('比較試験を開始します。ケースごとの結果を保存します。')
            for button in (*self.config_buttons,self.start_button,self.test_button,self.compare_button):button.setEnabled(False)
            for field in (*self.fields.values(),*self.combos.values(),*self.obstacles.values(),self.timeout_minutes,self.max_disparity,self.comparison_settings,self.compare_mode,self.live_view):field.setEnabled(False)
            self.stop_button.setEnabled(True)
            proc.start('/usr/bin/setsid',['/bin/bash',*args])
        except (ValueError,OSError,TypeError) as error:self.error(error)

    def start(self,experiment=False,extra=()):
        if self.active() or not self.environment_ready:return
        try:
            if self.max_disparity.value()%16:
                raise ValueError('Stereo/MaxDisparityは16の倍数で指定してください。')
            folder=PACKAGE/'logs'/('lab-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
            config_path,checked=save_config(self.collect(),folder)
            mark_run(folder, "stereo")
            self.runtime=folder;self.replaying=False
            (folder/'lab-request.json').write_text(json.dumps({'kind':'experiment' if experiment else 'interactive',
                'visualization':self.live_view.isChecked() if experiment else True,
                'wall_timeout_s':self.timeout_minutes.value()*60 if experiment else None, 'stereo_max_disparity':self.max_disparity.value()},indent=2),encoding='utf-8')
            if experiment:args=[str(PACKAGE/'scripts/experiment.sh'),'--config',str(config_path),'--runtime',str(folder),'--wall-timeout',str(self.timeout_minutes.value()*60),'--stereo-max-disparity',str(self.max_disparity.value()),*extra]
            if experiment and self.live_view.isChecked():
                args.append('--gui')
            if not experiment:args=[str(PACKAGE/'scripts/start.sh'),'config:='+str(config_path),'runtime:='+str(folder),'stereo_max_disparity:='+str(self.max_disparity.value()),*extra]
            if not experiment:
                args.extend(('command_topic:=/ino_lab_manual_' + uuid.uuid4().hex, 'manual_control:=true'))
                self.manual_lease = folder / 'manual-lease.json'
                self.manual_panel.show()
            proc=QProcess(self);self.process=proc;self.stopping=False
            env=QProcessEnvironment()
            for key,value in ros_environment().items():env.insert(key,value)
            proc.setProcessEnvironment(env);proc.setWorkingDirectory(str(PACKAGE))
            proc.setProcessChannelMode(QProcess.MergedChannels)
            proc.readyReadStandardOutput.connect(self.output)
            proc.finished.connect(self.finished);proc.errorOccurred.connect(self.process_error)
            self.log_file=(folder/'controller.log').open('w',encoding='utf-8')
            self.started_at = time.monotonic()
            self.log.clear();self.status.setText('Gazebo 起動中 · 保存先 '+str(folder))
            for b in (*self.config_buttons,self.start_button,self.test_button,self.compare_button):b.setEnabled(False)
            for field in (*self.fields.values(),*self.combos.values(),*self.obstacles.values(),self.timeout_minutes,self.max_disparity,self.comparison_settings,self.compare_mode,self.live_view):field.setEnabled(False)
            self.stop_button.setEnabled(True)
            # A process group owned by this panel, never a global pkill/ROS stop.
            proc.start('/usr/bin/setsid',['/bin/bash',*args])
        except Exception as e:self.error(e)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.FocusOut, QEvent.Type.Hide, QEvent.Type.WindowDeactivate):
            self.end_jog()
        return super().eventFilter(watched, event)

    def begin_jog(self, direction):
        if self.manual_lease is not None and self.active():
            self.manual_direction = direction
            self.refresh_jog()
            if self.manual_direction is not None:
                self.jog_timer.start()

    def refresh_jog(self):
        button = self.manual_buttons.get(self.manual_direction)
        if (button is None or not button.isDown() or not button.hasFocus()
                or not button.isVisible() or not button.window().isActiveWindow() or not self.active()):
            self.end_jog()
            return
        self.write_jog(self.manual_direction)

    def write_jog(self, direction):
        if self.manual_lease is None:
            return
        temp = self.manual_lease.with_suffix('.tmp')
        try:
            temp.write_text(json.dumps({'at_ns': time.monotonic_ns(), 'direction': direction}), encoding='utf-8')
            temp.replace(self.manual_lease)
        except OSError as error:
            self.jog_timer.stop()
            self.manual_direction = None
            self.status.setText(f'手動走行の指令を更新できません。指令は期限切れで停止します。 {error}')

    def end_jog(self):
        self.jog_timer.stop()
        if self.manual_direction is not None:
            self.manual_direction = None
            self.write_jog(None)

    def output(self):
        if self.process is None:return
        text=bytes(self.process.readAllStandardOutput()).decode('utf-8',errors='replace')
        self.log.appendPlainText(re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text).rstrip())
        if self.log_file:self.log_file.write(text);self.log_file.flush()

    def stop(self):
        if not self.active() or self.stopping:return
        self.end_jog()
        self.stopping=True;self.status.setText('停止中。地図DBと結果の保存を待っています。');self.stop_button.setEnabled(False)
        self._signal_stop()

    def _signal_stop(self):
        if not self.active():return
        pid=self.process.processId()
        try:
            if pid>0 and os.getpgid(pid)==pid:
                os.killpg(pid,signal.SIGINT)
                return
        except ProcessLookupError:pass
        # QProcess may be starting or setsid may not have run yet.
        QTimer.singleShot(100,self._signal_stop)

    def finished(self,code,status):
        self.end_jog()
        self.manual_lease = None
        self.manual_panel.hide()
        self.output()
        if self.log_file:self.log_file.close();self.log_file=None
        outcome = '中断' if self.stopping else '完了' if code == 0 else f'失敗（終了コード {code}）'
        if code and not self.stopping and self.runtime is not None:
            try:
                result = read_json(self.runtime / 'result.json')
                reason = result.get('stop_failure_detail') or result.get('stop_failure')
                if reason:
                    outcome += f' · {reason}'
            except (OSError, ValueError):
                pass
        self.status.setText(f'{outcome} · 保存先 {self.runtime} · 結果一覧とログを確認してください。')
        self.stop_button.setEnabled(False)
        for b in self.config_buttons:b.setEnabled(True)
        self.update_run_actions()
        for field in (*self.fields.values(),*self.combos.values(),*self.obstacles.values(),self.timeout_minutes,self.max_disparity,self.comparison_settings,self.compare_mode,self.live_view):field.setEnabled(True)
        self.refresh()
        self.sections.setCurrentIndex(self.log_index if code and not self.stopping else self.results_index)

    def process_error(self,error):
        if error==QProcess.FailedToStart:self.finished(-1,QProcess.CrashExit)

    def poll(self):
        if not self.active() or self.stopping or self.runtime is None or self.replaying:return
        try:
            progress = read_json(self.runtime / 'evaluation-progress.json')
        except (OSError, ValueError):
            progress = None
        if progress is not None and self.started_at is not None:
            elapsed = time.monotonic() - self.started_at
            self.status.setText(
                f"{progress['phase']} · ステップ {progress['step']}/{progress['total']} · "
                f"撮影ペア {progress['pairs']} · 経過 {elapsed:.0f} 秒 · 保存先 {self.runtime}"
            )
            return
        path=self.runtime/'slam-status.json'
        try:
            data=read_json(path)
            self.status.setText(f"{data.get('phase','実行中')} | 撮影ペア {data.get('captured_pairs',0)} | 軌跡 {data.get('slam_path_poses',0)} | 点群 {data.get('cloud_points',0)}")
        except (OSError,ValueError):pass

    def refresh(self):
        self.rows=filter_rows(list_results(), self.all_results.currentData())
        needle=self.result_filter.text().strip().casefold()
        visible=[row for row in self.rows if needle in ' '.join(str(row.get(key,'')) for key in ('name','mode','status','conditions')).casefold()]
        self.table.setSortingEnabled(False);self.table.setRowCount(len(visible))
        for i,row in enumerate(visible):
            values=[row['name'],row['mode'],row['status'],row.get('conditions'),row['pairs'],row['samples'],row.get('fraction'),row['rmse_m'],row.get('ground_area_m2'),row.get('cloud_points'),row.get('pose_age_s'),row['project_id'] or '未分類']
            for j,value in enumerate(values):
                item=QTableWidgetItem()
                if isinstance(value,(int,float)) and not isinstance(value,bool):item.setData(Qt.ItemDataRole.DisplayRole,value)
                else:item.setText('' if value is None else str(value))
                if j==0:item.setData(Qt.ItemDataRole.UserRole,row)
                self.table.setItem(i,j,item)
        self.table.setSortingEnabled(True)
        self.update_chart()

    def update_chart(self,*_):
        if not hasattr(self,'chart'):return
        self.chart.metric_key=self.chart_metric.currentData()
        self.chart.rows=[self.table.item(i,0).data(Qt.ItemDataRole.UserRole) for i in range(self.table.rowCount()) if self.table.item(i,0)]
        self.chart.update()

    def selected_result(self):
        item=self.table.item(self.table.currentRow(),0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def open_result(self):
        row=self.selected_result()
        if row:QDesktopServices.openUrl(QUrl.fromLocalFile(row['folder']))

    def replay_result(self):
        if self.active():return
        row=self.selected_result()
        if row is None:
            self.error(ValueError('結果を選択してください。'));return
        folder=Path(row['folder']).resolve()
        root=(PACKAGE/'logs').resolve()
        cloud=folder/'cloud.npz'
        if not folder.is_relative_to(root) or cloud.is_symlink() or not cloud.is_file():
            self.error(ValueError('保存点群が見つかりません。'));return
        self.runtime=folder;self.replaying=True;self.stopping=False
        proc=QProcess(self);self.process=proc
        env=QProcessEnvironment()
        for key,value in ros_environment().items():env.insert(key,value)
        proc.setProcessEnvironment(env);proc.setWorkingDirectory(str(PACKAGE))
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self.output)
        proc.finished.connect(self.finished);proc.errorOccurred.connect(self.process_error)
        self.log.clear();self.status.setText('保存点群の表示を起動中。座標系が未記録の旧結果はCLIで指定してください。')
        for b in (*self.config_buttons,self.start_button,self.test_button,self.compare_button):b.setEnabled(False)
        for field in (*self.fields.values(),*self.combos.values(),*self.obstacles.values(),self.timeout_minutes,self.max_disparity,self.comparison_settings,self.compare_mode,self.live_view):field.setEnabled(False)
        self.stop_button.setEnabled(True)
        proc.start('/usr/bin/setsid',['/bin/bash',str(PACKAGE/'scripts/replay.sh'),str(cloud)])

    def export_results(self):
        path,_=QFileDialog.getSaveFileName(self,'カメラ比較CSV','camera-results.csv','CSV (*.csv)')
        if path:
            try:Path(path).write_text(results_csv(self.rows),encoding='utf-8-sig')
            except Exception as e:self.error(e)

    def error(self,error):
        self.status.setText(str(error));QMessageBox.warning(self,'カメラ試験',str(error))
