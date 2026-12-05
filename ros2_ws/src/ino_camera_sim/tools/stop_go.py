"""Simulation-clock route sequencer with measured stop and capture gates."""
import math
from bisect import bisect_left, bisect_right


MAX_LINEAR_MPS = .01
MAX_ANGULAR_RADPS = .05
MAX_SAMPLE_GAP_S = .15


def speeds(twist):
    return (math.hypot(twist.linear.x, twist.linear.y, twist.linear.z),
            math.hypot(twist.angular.x, twist.angular.y, twist.angular.z))


def stationary(linear, angular):
    return abs(linear) <= MAX_LINEAR_MPS and abs(angular) <= MAX_ANGULAR_RADPS


def pair_motion(samples, left, right):
    """Report the measured speed envelope over both exposures and their interval."""
    earlier, later = sorted((left, right))
    first = bisect_right(samples, (earlier, math.inf, math.inf)) - 1
    last = bisect_left(samples, (later,))
    if first < 0 or last >= len(samples):
        return None
    interval = samples[first:last + 1]
    if any(b[0] - a[0] > MAX_SAMPLE_GAP_S for a, b in zip(interval, interval[1:])):
        return None
    if not all(math.isfinite(value) for row in interval for value in row):
        return None
    return interval[0][0], interval[-1][0], max(row[1] for row in interval), max(row[2] for row in interval)



class StopGo:
    def __init__(self, schedule, capture_mode, stop_timeout_s=30.):
        self.schedule = schedule
        self.capture_mode = capture_mode
        self.stop_timeout_s = stop_timeout_s
        self.index = 0
        self.started_at = None
        self.pair_count_at_stop = None
        self.stationary_since = None
        self.failed = None
        self.failure_detail = None
        self.last_now = None
        self.commands = []

    def tick(self, now, pair_count, truth_time, linear_speed, angular_speed, latest_pair=None):
        if self.last_now is not None and now < self.last_now:
            self.failed = 'simulation clock moved backwards'
            self.failure_detail = 'clock_moved_backwards'
        self.last_now = now
        if self.failed or self.index >= len(self.schedule):
            return 0., 0.
        if (truth_time is None or not math.isfinite(truth_time) or
                not 0 <= now - truth_time <= .5 or not math.isfinite(linear_speed) or
                not math.isfinite(angular_speed)):
            self.failed = 'odometry unavailable or stale'
            if truth_time is None:
                self.failure_detail = 'truth_odometry_missing'
            elif not all(math.isfinite(v) for v in (now, truth_time, linear_speed, angular_speed)):
                self.failure_detail = 'non_finite_value'
            elif now < truth_time:
                self.failure_detail = 'future_truth_timestamp'
            else:
                self.failure_detail = 'stale_truth_odometry'
            return 0., 0.
        if self.started_at is None:
            self.started_at = now
        seconds, linear, angular = self.schedule[self.index]
        stopping = linear == 0 and angular == 0
        elapsed = now - self.started_at
        if stopping:
            measured = (truth_time is not None and 0 <= now - truth_time <= .5 and
                        math.isfinite(linear_speed) and math.isfinite(angular_speed) and
                        stationary(linear_speed, angular_speed))
            if not measured:
                self.pair_count_at_stop = None
                self.stationary_since = None
            elif self.pair_count_at_stop is None:
                self.pair_count_at_stop = pair_count
                self.stationary_since = now
            captured = (self.capture_mode == 'continuous' or
                        self.pair_count_at_stop is not None and pair_count > self.pair_count_at_stop
                        and latest_pair is not None and len(latest_pair) == 2
                        and all(math.isfinite(t) and self.stationary_since <= t <= now for t in latest_pair))
            if elapsed >= seconds and measured and captured:
                self.index += 1
                self.started_at = None
                self.pair_count_at_stop = None
                self.stationary_since = None
            elif elapsed > seconds + self.stop_timeout_s:
                self.failed = 'stop or capture timeout'
                self.failure_detail = 'stop_or_capture_timeout'
        elif elapsed >= seconds:
            # Always publish a zero tick before the next phase.
            self.index += 1
            self.started_at = None
            linear = angular = 0.
        self.commands.append((now, linear, angular))
        return linear, angular

    @property
    def completed(self):
        return self.index >= len(self.schedule) and self.failed is None
