import unittest
from design_config import ROOT
from compare_custom import cases


class CompareTests(unittest.TestCase):
    def test_grid_and_one_factor_prevalidate(self):
        matrix={'camera.baseline_m':[.04,.08], 'capture.mode':['stop','continuous']}
        config=ROOT/'config/design.yaml'
        grid=cases(config,matrix,'grid')
        self.assertEqual(len(grid),4)
        self.assertEqual(len(cases(config,matrix,'one-factor')),4)
        self.assertTrue(all(c['world']['seed']==grid[0][1]['world']['seed'] for _,c in grid))
        with self.assertRaises(ValueError):cases(config,{'camera.baseline_m':[.04,-1]},'grid')
        with self.assertRaises(ValueError):cases(config,{'arbitrary':[1]},'grid')
