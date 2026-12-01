#include <fstream>

#include "numerical_main.hpp"

int main(int argc, char** argv) {
    if (argc == 1) return ino_trial::runMain();
    if (argc != 3 || std::string(argv[1]) != "--response") return 2;
    std::ofstream response(argv[2]);
    return response ? ino_trial::runMain(response) : 2;
}
