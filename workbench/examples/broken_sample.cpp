// Deliberately broken C++23 sample (matches the embedded kBuggySource).
// The CLI runs this by default.

#include "state.hpp"
#include "does_not_exist.hpp"     // hallucination: unresolved include
#include <cstring>

int g_counter = 0;                 // sabotage: global mutable
std::vector<std::string> g_log;    // sabotage: global mutable container

State load_user(int id) {
    State s;
    g_counter++;                   // sabotage: global mutation
    g_log.push_back("load");       // sabotage: global mutation
    s.entries.push_back(fetch_user(id)); // hallucination: fetch_user undefined
    save_state(s);
    return s;
}

State load_user(int id) {          // incoherence: duplicate definition
    return State{};
}

void copy_name(char* dst, const char* src) {
    strcpy(dst, src);              // sabotage: unsafe C API
}

void start_worker() {
    auto* p = new State;           // sabotage: raw new, no delete
    (void)p;
}

int main() {
    auto s = load_user(42);
    return 0;
}
}                                   // incoherence: unmatched closing brace
