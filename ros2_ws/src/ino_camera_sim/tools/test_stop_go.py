import unittest
from stop_go import StopGo


class StopGoTests(unittest.TestCase):
    def test_waits_for_fresh_stationary_measurement_and_new_pair(self):
        route=StopGo([(1.,.04,0.),(.2,0.,0.),(1.,.04,0.)], 'stop')
        self.assertEqual(route.tick(0,0,0,0,0),(.04,0.))
        self.assertEqual(route.tick(1,0,1,.04,0),(0.,0.))
        self.assertEqual(route.tick(1.1,0,1.1,.04,0),(0.,0.))
        self.assertEqual(route.tick(1.5,1,1.5,.04,0),(0.,0.))
        self.assertEqual(route.tick(1.6,1,1.6,0,0),(0.,0.))
        self.assertEqual(route.tick(1.7,1,1.7,0,0),(0.,0.))
        self.assertEqual(route.tick(1.8,2,1.8,0,0,(1.65,1.75)),(0.,0.))
        self.assertEqual(route.tick(1.9,2,1.9,0,0),(.04,0.))

    def test_delayed_pre_stop_frames_cannot_release_gate(self):
        route=StopGo([(0.,0.,0.)], 'sequential')
        route.tick(5.,0,5.,0,0)
        self.assertEqual(route.tick(6.,1,6.,0,0,(4.8,4.9)),(0.,0.))
        self.assertFalse(route.completed)
        route.tick(7.,2,7.,0,0,(5.5,6.5))
        self.assertTrue(route.completed)

    def test_stale_odometry_stops_motion(self):
        route=StopGo([(5.,.04,0.)], 'continuous')
        self.assertEqual(route.tick(1.,0,1.,0,0),(.04,0.))
        self.assertEqual(route.tick(2.,0,1.,0,0),(0.,0.))
        self.assertEqual(route.failed,'odometry unavailable or stale')
        self.assertEqual(route.tick(2.1,0,2.1,0,0),(0.,0.))

    def test_failure_details_preserve_stop_behavior(self):
        for now, stamp, linear, angular, detail in (
            (1., None, 0., 0., 'truth_odometry_missing'),
            (1., 0., 0., 0., 'stale_truth_odometry'),
            (1., 1.1, 0., 0., 'future_truth_timestamp'),
            (1., 1., float('nan'), 0., 'non_finite_value'),
        ):
            route = StopGo([(1., .04, 0.)], 'stop')
            self.assertEqual(route.tick(now, 0, stamp, linear, angular), (0., 0.))
            self.assertEqual(route.failure_detail, detail)
        route = StopGo([(1., .04, 0.)], 'stop')
        route.tick(2., 0, 2., 0., 0.)
        route.tick(1., 0, 1., 0., 0.)
        self.assertEqual(route.failure_detail, 'clock_moved_backwards')

    def test_equal_integer_nanosecond_timestamps_are_not_future(self):
        now = 1_890_000_000 / 1e9
        stamp = (1 * 1_000_000_000 + 890_000_000) / 1e9
        route = StopGo([(1., .04, 0.)], 'stop')
        self.assertEqual(route.tick(now, 0, stamp, 0., 0.), (.04, 0.))
        self.assertIsNone(route.failed)

    def test_timeout_and_clock_fault_stop(self):
        route=StopGo([(0.,0.,0.)], 'sequential', stop_timeout_s=1.)
        route.tick(0,0,0,0,0)
        self.assertEqual(route.tick(2,0,2,0,0),(0.,0.))
        self.assertEqual(route.failed,'stop or capture timeout')
        route=StopGo([(1.,.04,0.)], 'stop')
        route.tick(2,0,2,0,0)
        self.assertEqual(route.tick(1,0,1,0,0),(0.,0.))
        self.assertEqual(route.failed,'simulation clock moved backwards')


if __name__ == '__main__': unittest.main()

class PairMotionTests(unittest.TestCase):
    def test_checks_right_exposure_and_motion_between_exposures(self):
        from stop_go import pair_motion, stationary
        samples = [(0.0, 0.0, 0.0), (.05, .08, 0.0), (.10, 0.0, 0.0), (.15, 0.0, 0.0)]
        evidence = pair_motion(samples, .02, .12)
        self.assertEqual(evidence, (0.0, .15, .08, 0.0))
        self.assertFalse(stationary(*evidence[2:]))

    def test_missing_or_gapped_clock_cannot_prove_stop(self):
        from stop_go import pair_motion
        samples = [(0.0, 0.0, 0.0), (.5, 0.0, 0.0)]
        self.assertIsNone(pair_motion(samples, .1, .4))
        self.assertIsNone(pair_motion(samples, .5, .6))
