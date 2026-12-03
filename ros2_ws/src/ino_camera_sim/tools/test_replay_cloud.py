import tempfile
import unittest
from pathlib import Path
import numpy as np
from replay_cloud import load_cloud


class SavedCloudTests(unittest.TestCase):
    def test_frame_is_required_for_legacy_file_and_round_trips(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'cloud.npz'
            np.savez_compressed(path, xyz=[[1., 2., 3.]])
            with self.assertRaises(ValueError):
                load_cloud(path)
            points, frame = load_cloud(path, 'map')
            self.assertEqual(frame, 'map')
            np.testing.assert_allclose(points, [[1., 2., 3.]])
            np.savez_compressed(path, xyz=points, frame_id='map')
            self.assertEqual(load_cloud(path)[1], 'map')

    def test_nonfinite_points_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'cloud.npz'
            np.savez_compressed(path, xyz=[[float('nan'), 0, 0]], frame_id='map')
            with self.assertRaises(ValueError):
                load_cloud(path)
