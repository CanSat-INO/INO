#include "DriveScaffold.h"

#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<DriveScaffold&>().update(std::declval<const DriveInputs&>(), 0.05f)),
    DriveOutputs>);

int main() { DriveScaffold scaffold; (void)scaffold.update(DriveInputs{}, 0.05f); }
