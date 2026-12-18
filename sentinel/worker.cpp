#include "protocol/CommandHandler.h"
#include <iostream>
#include <string>

// A disposable cache instance. No network listener or shared data.
int main() {
    cache::CacheEngine engine;
    cache::CommandHandler handler(engine);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::cout << handler.execute(line) << std::endl;
    }
}
