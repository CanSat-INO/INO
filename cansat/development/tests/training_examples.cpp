// 教材専用の小さな例。本番のScaffoldや実機パラメータではない。
#include "ino/types.hpp"
#include "ino/math.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>

namespace lesson {
// Main: 有効かつ同じ時計で新鮮な入力だけ、待機から観測状態へ進める。
enum class State { Waiting, Observing };
State step(State state, bool valid, ino::Stamp sample, ino::Stamp now) {
    return valid && ino::isFresh(sample, now, 100000000) ? State::Observing : state;
}
// Drive: 仮の左右速度計算。実機の運動学・安全設計ではない。
std::array<double, 2> wheels(double v, double w, double width, double limit, bool fresh) {
    if (!fresh) return {0., 0.};
    return {std::clamp(v-w*width/2, -limit, limit), std::clamp(v+w*width/2, -limit, limit)};
}
// Camera: 教材のIDと左右有無の照合。実機の保持・再送処理ではない。
bool accept_pair(unsigned request, unsigned left, unsigned right, bool has_left, bool has_right, bool already_done) {
    return request && !already_done && has_left && has_right && request == left && request == right;
}
}

int main() {
    using ino::ClockDomain;
    const ino::Stamp now{ClockDomain::Monotonic, 200000000};
    assert(lesson::step(lesson::State::Waiting, true, {ClockDomain::Monotonic, 150000000}, now) == lesson::State::Observing);
    assert(lesson::step(lesson::State::Waiting, false, {ClockDomain::Monotonic, 150000000}, now) == lesson::State::Waiting);
    assert(lesson::step(lesson::State::Waiting, true, {ClockDomain::Monotonic, 1}, now) == lesson::State::Waiting);
    auto both = lesson::wheels(.1, 1., .2, .15, true);
    assert(std::abs(both[0]) < 1e-9 && std::abs(both[1]-.15) < 1e-9);
    auto stopped = lesson::wheels(.1, 1., .2, .15, false);
    assert(stopped[0] == 0 && stopped[1] == 0);
    assert(lesson::accept_pair(7, 7, 7, true, true, false));
    assert(!lesson::accept_pair(7, 7, 8, true, true, false));
    assert(!lesson::accept_pair(7, 7, 7, true, false, false));
    assert(!lesson::accept_pair(7, 7, 7, true, true, true));
}
