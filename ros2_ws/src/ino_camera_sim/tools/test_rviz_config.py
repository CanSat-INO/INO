"""Protect live-map QoS compatibility for RViz."""
from pathlib import Path
import unittest
import yaml


class RvizConfigTests(unittest.TestCase):
    def test_cloud_map_uses_live_subscriber_qos(self):
        path = Path(__file__).resolve().parents[1] / 'config/stereo.rviz'
        config = yaml.safe_load(path.read_text())
        cloud = next(item for item in config['Visualization Manager']['Displays']
                     if item.get('Name') == 'SLAM Map cloud')
        self.assertEqual(cloud['Topic']['Value'], '/cloud_map')
        self.assertEqual(cloud['Topic']['Reliability Policy'], 'Best Effort')
        self.assertEqual(cloud['Topic']['Durability Policy'], 'Volatile')
        self.assertEqual(config['Visualization Manager']['Global Options']['Fixed Frame'], 'map')


if __name__ == '__main__':
    unittest.main()
