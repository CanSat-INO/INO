#include "CameraScaffold.h"

#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<CameraScaffold&>().update(std::declval<const CameraInputs&>(), 0.05f)),
    CameraOutputs>);

int main() { CameraScaffold scaffold; (void)scaffold.update(CameraInputs{}, 0.05f); }
