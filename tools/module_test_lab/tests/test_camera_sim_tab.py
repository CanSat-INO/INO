import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import Mock,patch
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QProcess
    from camera_sim_tab import CameraSimTab
    HAVE_QT=True
except ImportError:HAVE_QT=False


@unittest.skipUnless(HAVE_QT,'PySide6 unavailable')
class CameraPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):self.tab=CameraSimTab()
    def tearDown(self):
        self.tab.process=None;self.tab.timer.stop();self.tab.deleteLater();self.app.processEvents()

    def test_extended_settings_and_presets_round_trip(self):
        from camera_bridge import load_config
        config=load_config()
        self.tab.apply_config(config)
        self.tab.fields[('test','speed_mps')].setValue(.001)
        self.tab.obstacles['cones'].setPlainText('[[1.5, -0.2]]')
        collected=self.tab.collect()
        self.assertEqual(collected['test']['speed_mps'],.001)
        self.assertEqual(collected['world']['cones'],[[1.5,-.2]])
        self.tab.apply_preset(.18,30.,.04)
        collected=self.tab.collect()
        self.assertEqual(collected['camera']['baseline_m'],.04)
        self.assertEqual(collected['camera']['height_m'],.18)
        self.assertEqual(collected['camera']['pitch_down_deg'],30.)
        self.assertEqual(collected['camera']['forward_m'],.08)
        self.assertEqual(collected['capture']['jpeg_quality'],95)
        self.tab.obstacles['cones'].setPlainText('broken')
        with self.assertRaises(ValueError):self.tab.collect()

    def test_comparison_graph_renders_with_missing_and_valid_metrics(self):
        self.tab.chart.rows=[{'name':'valid','rmse_m':.2}, {'name':'missing','rmse_m':None}]
        self.tab.chart.metric_key='rmse_m'
        self.tab.resize(1280,1000)
        self.tab.show()
        self.app.processEvents()
        self.assertFalse(self.tab.chart.grab().isNull())

    def test_default_config_and_environment_gate(self):
        if self.tab.environment_ready:
            self.assertIsNotNone(self.tab.config)
        self.assertEqual(self.tab.start_button.isEnabled(), self.tab.environment_ready)
        self.assertEqual(self.tab.test_button.isEnabled(), self.tab.environment_ready)
        self.assertFalse(self.tab.stop_button.isEnabled())

    def test_sorted_and_filtered_selection_keeps_correct_result(self):
        rows=[{'name':'first','folder':'/a','mode':'stop','status':'ok','pairs':10,'samples':1,'rmse_m':2.,'project_id':None},
              {'name':'second','folder':'/b','mode':'continuous','status':'ok','pairs':2,'samples':1,'rmse_m':.1,'project_id':None}]
        with patch('camera_sim_tab.list_results',return_value=rows),patch('camera_sim_tab.filter_rows',side_effect=lambda rows,_:rows):
            self.tab.refresh()
            self.tab.table.sortItems(4)
            self.tab.table.selectRow(0)
            self.assertEqual(self.tab.selected_result()['folder'],'/b')
            self.tab.result_filter.setText('stop')
            self.assertEqual(self.tab.table.rowCount(),1)
            self.tab.table.selectRow(0)
            self.assertEqual(self.tab.selected_result()['folder'],'/a')

    def test_comparison_fields_count_and_advanced_json(self):
        matrix, count = self.tab.comparison_matrix()
        self.assertEqual(count, 4)
        self.assertEqual(matrix['camera.baseline_m'], [0.04, 0.08])
        self.tab.comparison_fields['camera.width'].setText('320,640,1280')
        self.assertEqual(self.tab.comparison_matrix()[1], 12)
        self.tab.compare_mode.setCurrentIndex(1)
        self.assertEqual(self.tab.comparison_matrix()[1], 7)
        self.tab.comparison_settings.setCurrentIndex(1)
        self.tab.matrix.setPlainText('{"camera.height_m": [0.12]}')
        self.assertEqual(self.tab.comparison_matrix(), ({'camera.height_m': [.12]}, 1))

    def test_jog_focus_loss_releases_lease(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QFocusEvent

        with TemporaryDirectory() as folder, patch.object(self.tab, 'active', return_value=True):
            self.tab.manual_lease = Path(folder) / 'lease.json'
            self.tab.manual_panel.show()
            self.tab.show()
            self.tab.activateWindow()
            button = self.tab.manual_buttons['forward']
            button.setFocus()
            self.app.processEvents()
            button.setDown(True)
            self.tab.begin_jog('forward')
            self.assertTrue(self.tab.jog_timer.isActive())
            self.assertEqual(json.loads(self.tab.manual_lease.read_text())['direction'], 'forward')
            self.app.sendEvent(button, QFocusEvent(QEvent.Type.FocusOut))
            self.assertFalse(self.tab.jog_timer.isActive())
            self.assertIsNone(json.loads(self.tab.manual_lease.read_text())['direction'])
            self.tab.refresh_jog()
            self.assertIsNone(self.tab.manual_direction)

    def test_missing_saved_cloud_does_not_launch_process(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            self.tab.rows=[{'folder':temp}]
            with patch.object(self.tab,'selected_result',return_value=self.tab.rows[0]), patch.object(self.tab,'error') as error:
                self.tab.replay_result()
            error.assert_called_once()
            self.assertIsNone(self.tab.process)

    def test_stop_never_signals_process_group_zero(self):
        proc=Mock();proc.state.return_value=QProcess.Starting;proc.processId.return_value=0
        self.tab.process=proc
        with patch('camera_sim_tab.os.killpg') as kill,patch('camera_sim_tab.QTimer.singleShot') as retry:
            self.tab.stop();kill.assert_not_called();retry.assert_called_once()
        self.assertTrue(self.tab.stopping)

    def test_stop_does_not_signal_an_unowned_process_group(self):
        proc=Mock();proc.state.return_value=QProcess.Running;proc.processId.return_value=123
        self.tab.process=proc
        with patch('camera_sim_tab.os.getpgid',return_value=999),patch('camera_sim_tab.os.killpg') as kill,patch('camera_sim_tab.QTimer.singleShot'):
            self.tab.stop();kill.assert_not_called()

    def test_stop_signals_own_group_only_once(self):
        proc=Mock();proc.state.return_value=QProcess.Running;proc.processId.return_value=123
        self.tab.process=proc
        with patch('camera_sim_tab.os.getpgid',return_value=123),patch('camera_sim_tab.os.killpg') as kill:
            self.tab.stop();self.tab.stop();self.assertEqual(kill.call_count,1);self.assertEqual(kill.call_args.args[0],123)

if __name__=='__main__':unittest.main()
