"""Exercise numerical flight independently of Gazebo and owner algorithms."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'hybrid_trials'))
from air import Air
from fields import prepare_field


def test_numerical_flight_reaches_rest_and_exposes_only_sensor_samples(tmp_path):
    spec = {'height_m': .5, 'lift_duration_s': 3., 'wind_east_mps': 0.,
            'wind_north_mps': 0., 'faults': {}, 'seed': 27}
    flight = Air(spec, prepare_field('standard', tmp_path))
    phases = []
    for tick in range(600):
        now = tick * 20_000_000
        flight.advance(now, now)
        phase = flight.flight.phase()
        if not phases or phases[-1] != phase:
            phases.append(phase)
        if phase == 'rest':
            break
    assert phases == ['ground_wait', 'ascent', 'aloft_wait', 'descent_stowed', 'post_contact', 'rest']
    assert set(flight.sensors) == {'imu', 'gnss', 'pressure'}
    assert all(sample['source'] == 'numerical' for sample in flight.sensors.values())
    assert not {'phase', 'ground_truth', 'release_confirmed', 'landing_confirmed'} & flight.sensors.keys()


def test_numerical_flight_rejects_clock_discontinuities(tmp_path):
    import pytest
    spec = {'height_m': .5, 'lift_duration_s': 3., 'wind_east_mps': 0.,
            'wind_north_mps': 0., 'faults': {}, 'seed': 27}
    flight = Air(spec, prepare_field('standard', tmp_path))
    flight.advance(1_000_000_000, 1_000_000_000)
    with pytest.raises(ValueError, match='clock discontinuity'):
        flight.advance(999_000_000, 1_001_000_000)
    with pytest.raises(ValueError, match='clock discontinuity'):
        flight.advance(2_100_000_000, 2_100_000_000)
