import csv
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from camera_bridge import ros_environment,list_results,results_csv,load_config,PACKAGE


class CameraBridgeTests(unittest.TestCase):
    def test_venv_not_inherited_by_ros(self):
        with patch.dict(os.environ,{'VIRTUAL_ENV':'/tmp/test-venv','PYTHONHOME':'/tmp/test-venv','PATH':'/tmp/test-venv/bin:/usr/bin:/bin'}):
            env=ros_environment()
        self.assertNotIn('VIRTUAL_ENV',env);self.assertNotIn('PYTHONHOME',env)
        self.assertEqual(env['PATH'],'/usr/bin:/bin')

    def test_result_distinguishes_completed_from_tracking(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);folder=root/'logs'/'test';folder.mkdir(parents=True)
            result={'completed':True,'mode':'sequential','matched_samples':3,'tracking_valid_fraction':1,'final_pose_age_s':0,'image_pairs':4}
            (folder/'result.json').write_text(json.dumps(result))
            rows=list_results(root)
            self.assertIn('要確認',rows[0]['status'])
            result['matched_samples']=20;(folder/'result.json').write_text(json.dumps(result))
            self.assertIn('目安を満たす',list_results(root)[0]['status'])
            result.update(tracking_valid_fraction=.2,observed_ground_grid_area_m2=.4,cloud_points=140,final_pose_age_s=5)
            (folder/'result.json').write_text(json.dumps(result))
            row=list_results(root)[0]
            self.assertIn('追跡喪失',row['status'])
            self.assertEqual((row['ground_area_m2'],row['cloud_points'],row['pose_age_s']),(.4,140,5))
            result['completed']=False;(folder/'result.json').write_text(json.dumps(result))
            self.assertEqual(list_results(root)[0]['status'],'未完了')

    def test_comparison_case_uses_parent_project_manifest(self):
        from simulation_runs import mark_run, filter_rows
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ,{'CANSAT_LAB_PROJECT_ID':'a'*32}):
            root=Path(temp); parent=root/'logs'/'suite'; case=parent/'comparison'/'case-0001'
            case.mkdir(parents=True);mark_run(parent,'stereo-comparison')
            (case.parent/'summary.json').write_text(json.dumps({'cases':[{'folder':case.name,'changes':{'camera.baseline_m':.04}}]}))
            (case/'result.json').write_text(json.dumps({'completed': True,'matched_samples': 12,
                'tracking_valid_fraction': 1,'final_pose_age_s': 0,'cloud_points': 24}))
            rows=filter_rows(list_results(root),False)
            actual=next(row for row in rows if row['name']=='suite/case-0001')
            self.assertEqual(actual['project_id'],'a'*32)
            self.assertEqual(actual['cloud_points'],24)
            self.assertIn('camera.baseline_m',actual['conditions'])
            with patch.dict(os.environ,{'CANSAT_LAB_PROJECT_ID':'b'*32}):
                self.assertEqual(filter_rows(list_results(root),False),[])

    def test_incomplete_json_and_external_symlink_are_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);logs=root/'logs';logs.mkdir();broken=logs/'broken';broken.mkdir();(broken/'result.json').write_text('{')
            outside=root/'outside';outside.mkdir();(outside/'result.json').write_text('{"completed":true}')
            (logs/'link').symlink_to(outside,target_is_directory=True)
            self.assertEqual(list_results(root),[])

    def test_legacy_settings_gain_disparity_default_and_new_value_round_trips(self):
        from camera_bridge import save_config
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            legacy=folder/'legacy.json'
            legacy.write_text(json.dumps({'camera': {'baseline_m': .04}}))
            config=load_config(legacy)
            self.assertEqual(config['stereo']['max_disparity'],128)
            config['stereo']['max_disparity']=192
            path,checked=save_config(config,folder/'run')
            self.assertEqual(checked['stereo']['max_disparity'],192)
            self.assertEqual(load_config(path)['stereo']['max_disparity'],192)
            config['stereo']['max_disparity']=123
            with self.assertRaises(ValueError):save_config(config,folder/'invalid')

    def test_csv_has_no_local_folder_path(self):
        rows=[{'name':'sample','mode':'continuous','status':'未完了','pairs':2,'samples':0,'fraction':0,'rmse_m':None,'moving_captures':1,'stereo_skew_s':0,'folder':'/private/path'}]
        raw=results_csv(rows);self.assertNotIn('/private',raw)
        self.assertEqual(list(csv.DictReader(io.StringIO(raw)))[0]['pairs'],'2')

    @unittest.skipUnless(PACKAGE.exists() and Path('/usr/bin/python3').exists(),'camera package unavailable')
    def test_config_helper_works_without_ros_in_test_lab_python(self):
        config=load_config()
        self.assertEqual(config['camera']['width'],640)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'invalid.json';config['camera']['baseline_m']=-1;path.write_text(json.dumps(config))
            with self.assertRaises(ValueError):load_config(path)

if __name__=='__main__':unittest.main()
