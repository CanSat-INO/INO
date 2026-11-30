#include "MainScaffold.h"

#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<MainScaffold&>().update(std::declval<const MainInputs&>(), 0.05f)),
    MainOutputs>);

int main() {}
