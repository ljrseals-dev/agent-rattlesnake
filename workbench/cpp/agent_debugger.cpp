// agent_debugger.cpp — C++23 debugging telemetry workbench
// build:  g++ -std=c++23 -O2 agent_debugger.cpp -o agent_debugger
//         clang++ -std=c++23 -O2 agent_debugger.cpp -o agent_debugger
//
// REGIONS (where things live in this file):
//   R1 Telemetry        — ring-buffer log server + JSON export
//   R2 Project files    — placeholder translated headers (symbol tables)
//   R3 Sources          — buggy + clean C++23 samples
//   R4 Lexical helpers  — strip(), Locator, line_snippet(), trim()
//   R5 Analyzer         — hallucination / sabotage / incoherence detectors
//   R6 Apply fix        — mechanical, reversible corrections
//   R7 Master prompt    — restartable agent prompt generator
//   R8 Main             — pipeline orchestration + reporting

#include <algorithm>
#include <cctype>
#include <chrono>
#include <expected>
#include <format>
#include <iostream>
#include <map>
#include <optional>
#include <ranges>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include <version>

#if defined(__cpp_lib_print) && __cpp_lib_print >= 202207L
#include <print>
#define HAS_STD_PRINT 1
#else
#define HAS_STD_PRINT 0
#endif

// ---------------------------------------------------------------- out()
template <class... Args>
void out(std::format_string<Args...> fmt, Args&&... args) {
#if HAS_STD_PRINT
    std::print(fmt, std::forward<Args>(args)...);
#else
    std::cout << std::format(fmt, std::forward<Args>(args)...);
#endif
}

// ================================================================
// R1 — TELEMETRY SERVER
// ================================================================
enum class Level { Info, Warn, Error, Ok };

struct LogRecord {
    std::size_t seq;
    std::string ts;
    Level       level;
    std::string event;
    std::string detail;
};

class Telemetry {
public:
    static Telemetry& instance() { static Telemetry t; return t; }

    void log(Level lvl, std::string event, std::string detail = {}) {
        records_.push_back({++seq_, now_iso(), lvl,
                            std::move(event), std::move(detail)});
        if (records_.size() > kMax) records_.erase(records_.begin());
        if (echo_) print_record(records_.back());
    }
    void set_echo(bool e) { echo_ = e; }
    const std::vector<LogRecord>& records() const { return records_; }
    void clear() { records_.clear(); }

    std::string export_json() const {
        std::string j = "[\n";
        bool first = true;
        for (const auto& r : records_) {
            if (!first) j += ",\n";
            first = false;
            j += std::format(
                "  {{\"seq\":{},\"ts\":\"{}\",\"level\":\"{}\","
                "\"event\":\"{}\",\"detail\":\"{}\"}}",
                r.seq, r.ts, level_str(r.level), r.event, r.detail);
        }
        j += "\n]\n";
        return j;
    }

private:
    static const char* level_str(Level l) {
        switch (l) {
            case Level::Info:  return "info";
            case Level::Warn:  return "warn";
            case Level::Error: return "error";
            case Level::Ok:    return "ok";
        }
        return "?";
    }
    static std::string now_iso() {
        using namespace std::chrono;
        auto now = system_clock::now();
        auto t   = system_clock::to_time_t(now);
        auto ms  = duration_cast<milliseconds>(now.time_since_epoch()) % 1000;
        std::tm tm{};
#ifdef _WIN32
        localtime_s(&tm, &t);
#else
        localtime_r(&t, &tm);
#endif
        return std::format("{:04}-{:02}-{:02}T{:02}:{:02}:{:02}.{:03}",
            tm.tm_year + 1900, tm.tm_mon + 1, tm.tm_mday,
            tm.tm_hour, tm.tm_min, tm.tm_sec, static_cast<int>(ms.count()));
    }
    static void print_record(const LogRecord& r) {
        const char* l = "INFO";
        switch (r.level) {
            case Level::Info:  l = "INFO "; break;
            case Level::Warn:  l = "WARN "; break;
            case Level::Error: l = "ERROR"; break;
            case Level::Ok:    l = "OK   "; break;
        }
        out("[{}] {} {} {}\n", r.ts.substr(11), l, r.event, r.detail);
    }

    std::vector<LogRecord> records_;
    std::size_t seq_ = 0;
    bool echo_ = true;
    static constexpr std::size_t kMax = 5000;
};

// ================================================================
// R2 — PLACEHOLDER TRANSLATED FILES (symbol tables live here)
// ================================================================
struct ProjectFile {
    std::string              path;
    std::string              content;
    std::vector<std::string> provides;   // symbols other TUs may call
};

using Project = std::vector<ProjectFile>;

Project make_project() {
    return {
        { "state.hpp", R"CPP(#pragma once
#include <string>
#include <vector>

struct State {
    std::vector<std::string> entries;
};

void save_state(const State& s);
State load_state();
)CPP", { "State", "save_state", "load_state" } },

        { "config.hpp", R"CPP(#pragma once
inline constexpr int kMaxUsers  = 1024;
inline constexpr int kTimeoutMs = 5000;
)CPP", { "kMaxUsers", "kTimeoutMs" } },
    };
}

// ================================================================
// R3 — BUGGY + CLEAN C++23 SOURCES
// ================================================================
inline constexpr std::string_view kBuggySource = R"CPP(
#include "state.hpp"
#include "does_not_exist.hpp"
#include <cstring>

int g_counter = 0;
std::vector<std::string> g_log;

State load_user(int id) {
    State s;
    g_counter++;
    g_log.push_back("load");
    s.entries.push_back(fetch_user(id));
    save_state(s);
    return s;
}

State load_user(int id) {
    return State{};
}

void copy_name(char* dst, const char* src) {
    strcpy(dst, src);
}

void start_worker() {
    auto* p = new State;
    (void)p;
}

int main() {
    auto s = load_user(42);
    return 0;
}
}
)CPP";

inline constexpr std::string_view kCleanSource = R"CPP(
#include "state.hpp"

State load_user(int id) {
    State s;
    s.entries.push_back(std::to_string(id));
    save_state(s);
    return s;
}

int main() {
    auto s = load_user(42);
    return 0;
}
)CPP";

// ================================================================
// R4 — LEXICAL HELPERS (strip preserves length → indices map 1:1)
// ================================================================
std::string strip_code(std::string_view src) {
    std::string out; out.reserve(src.size());
    std::size_t i = 0, n = src.size();
    while (i < n) {
        char c = src[i];
        if (c == '/' && i + 1 < n && src[i+1] == '/') {
            while (i < n && src[i] != '\n') { out += ' '; ++i; }
            continue;
        }
        if (c == '/' && i + 1 < n && src[i+1] == '*') {
            out += "  "; i += 2;
            while (i < n && !(src[i] == '*' && i + 1 < n && src[i+1] == '/')) {
                out += (src[i] == '\n') ? '\n' : ' '; ++i;
            }
            if (i < n) { out += "  "; i += 2; }
            continue;
        }
        if (c == 'R' && i + 1 < n && src[i+1] == '"') {
            out += "  "; i += 2;
            std::string delim;
            while (i < n && src[i] != '(') { delim += src[i]; out += ' '; ++i; }
            if (i < n) { out += ' '; ++i; }
            std::string endm = ")" + delim + "\"";
            while (i < n && src.compare(i, endm.size(), endm) != 0) {
                out += (src[i] == '\n') ? '\n' : ' '; ++i;
            }
            for (std::size_t k = 0; k < endm.size() && i < n; ++k, ++i) out += ' ';
            continue;
        }
        if (c == '"' || c == '\'') {
            char q = c; out += ' '; ++i;
            while (i < n && src[i] != q) {
                if (src[i] == '\\' && i + 1 < n) { out += "  "; i += 2; }
                else { out += (src[i] == '\n') ? '\n' : ' '; ++i; }
            }
            if (i < n) { out += ' '; ++i; }
            continue;
        }
        out += c; ++i;
    }
    return out;
}

class Locator {
public:
    explicit Locator(std::string_view src) {
        std::size_t start = 0;
        for (std::size_t i = 0; i < src.size(); ++i)
            if (src[i] == '\n') { lines_.push_back({start, i}); start = i + 1; }
        lines_.push_back({start, src.size()});
    }
    std::pair<std::size_t, std::size_t> locate(std::size_t index) const {
        std::size_t lo = 0, hi = lines_.size() - 1;
        while (lo < hi) {
            std::size_t mid = (lo + hi + 1) / 2;
            if (lines_[mid].first <= index) lo = mid; else hi = mid - 1;
        }
        return { lo + 1, index - lines_[lo].first + 1 };
    }
private:
    std::vector<std::pair<std::size_t, std::size_t>> lines_;
};

std::string line_snippet(std::string_view src, std::size_t line) {
    std::size_t start = 0;
    for (std::size_t i = 1; i < line; ++i) {
        auto p = src.find('\n', start);
        if (p == std::string_view::npos) return {};
        start = p + 1;
    }
    auto end = src.find('\n', start);
    std::string s(src.substr(start,
        end == std::string_view::npos ? std::string_view::npos : end - start));
    auto a = s.find_first_not_of(" \t\r");
    auto b = s.find_last_not_of(" \t\r");
    if (a == std::string::npos) return {};
    return s.substr(a, b - a + 1);
}

std::string_view trim(std::string_view s) {
    std::size_t a = 0, b = s.size();
    while (a < b && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    while (b > a && std::isspace(static_cast<unsigned char>(s[b-1]))) --b;
    return s.substr(a, b - a);
}

std::string numbered_source(std::string_view src) {
    std::string r; std::size_t line = 1, start = 0;
    while (start <= src.size()) {
        auto end = src.find('\n', start);
        auto l = (end == std::string_view::npos) ? src.substr(start)
                                                 : src.substr(start, end - start);
        r += std::format("{:4} | {}\n", line, l);
        if (end == std::string_view::npos) break;
        start = end + 1; ++line;
    }
    return r;
}

// ================================================================
// R5 — ANALYZER
// ================================================================
enum class Category { Hallucination, Sabotage, Incoherence };
enum class Severity { Critical, High, Medium, Low };

struct Finding {
    std::string id;
    Category    category;
    Severity    severity;
    std::size_t line = 0, col = 0;
    std::string message;
    std::string evidence;
    std::string fix_kind;    // "remove-char" | "append-closers" | "remove-line" | "manual"
    std::size_t fix_index = 0;
    char        fix_char  = 0;
};

std::string_view to_str(Category c) {
    switch (c) {
        case Category::Hallucination: return "hallucination";
        case Category::Sabotage:      return "sabotage";
        case Category::Incoherence:   return "incoherence";
    }
    return "?";
}
std::string_view to_str(Severity s) {
    switch (s) {
        case Severity::Critical: return "critical";
        case Severity::High:     return "high";
        case Severity::Medium:   return "medium";
        case Severity::Low:      return "low";
    }
    return "?";
}

struct AnalyzeOptions {
    std::set<std::string> project_paths;
    std::set<std::string> project_symbols;
    std::map<std::string, std::vector<std::string>> provided_by;
};

const std::set<std::string> kKeywords = {
    "if","else","for","while","do","switch","case","break","continue","return",
    "function","class","struct","enum","namespace","template","typename","using",
    "try","catch","finally","throw","typeof","sizeof","alignof","decltype","typeid",
    "new","delete","this","true","false","nullptr","void","auto","const","constexpr",
    "static","inline","extern","mutable","volatile","virtual","override","final",
    "public","private","protected","friend","operator","noexcept","co_await","co_yield",
    "co_return","requires","concept","consteval","constinit","export","import","module",
    "and","or","not","xor","bitand","bitor","compl","and_eq","or_eq","xor_eq","not_eq"
};

const std::set<std::string> kStdlib = {
    "to_string","stoi","stol","stod","stoll","format","print","println",
    "size","empty","begin","end","data","swap","move","forward",
    "min","max","clamp","sort","find","count","reverse","copy","fill",
    "make_pair","make_unique","make_shared","make_optional","make_tuple",
    "sqrt","pow","abs","floor","ceil","round","log","exp","sin","cos",
    "memcpy","memset","memmove","strlen","strcmp","strcpy","strcat",
    "malloc","calloc","realloc","free","exit","abort","atexit",
    "assert","getline","emplace_back","push_back","pop_back","emplace","insert","erase",
    "clear","resize","reserve","shrink_to_fit","lock_guard","unique_lock","scoped_lock",
    "thread","async","launch","this_thread","get_id","yield","sleep_for","sleep_until",
    "distance","advance","next","prev","lower_bound","upper_bound","binary_search",
    "equal_range","accumulate","partial_sum","iota","generate","transform",
    "any_of","all_of","none_of","for_each","reduce","numeric_limits","isnan","isinf",
    "isfinite","duration_cast","system_clock","steady_clock","pair","tuple","optional",
    "variant","expected","string","string_view","vector","array","map","set",
    "unordered_map","unordered_set","unique_ptr","shared_ptr","weak_ptr","span",
    "ifstream","ofstream","fstream","stringstream","ostringstream","istringstream",
    "endl","flush","cout","cerr","cin","clog","printf","fprintf","puts","getchar",
    "putchar","main"
};

const std::set<std::string> kUnsafeAPIs = {
    "strcpy","strcat","sprintf","vsprintf","gets","scanf","sscanf",
    "malloc","calloc","realloc","free","alloca","system","popen","tmpnam"
};

bool uses_symbol(std::string_view s, std::string_view sym) {
    std::size_t pos = 0;
    while ((pos = s.find(sym, pos)) != std::string_view::npos) {
        bool left_ok  = (pos == 0) ||
            !(std::isalnum(static_cast<unsigned char>(s[pos-1])) || s[pos-1] == '_');
        bool right_ok = (pos + sym.size() >= s.size()) ||
            !(std::isalnum(static_cast<unsigned char>(s[pos+sym.size()])) || s[pos+sym.size()] == '_');
        if (left_ok && right_ok) return true;
        pos += sym.size();
    }
    return false;
}

std::vector<Finding> analyze(std::string_view src, const AnalyzeOptions& opts) {
    std::vector<Finding> findings;
    std::string stripped = strip_code(src);
    std::string_view sv = stripped;
    Locator locator(src);
    std::size_t next_id = 0;

    auto add = [&](Category cat, Severity sev, std::size_t index,
                   std::string msg, std::string fix_kind = "manual",
                   std::size_t fix_index = 0, char fix_char = 0) {
        auto [line, col] = locator.locate(index);
        std::string id(1, cat == Category::Hallucination ? 'H'
                         : cat == Category::Sabotage    ? 'S' : 'I');
        id += std::to_string(++next_id);
        findings.push_back({std::move(id), cat, sev, line, col,
                            std::move(msg), line_snippet(src, line),
                            std::move(fix_kind), fix_index, fix_char});
    };

    // ---- 1. Brackets: incoherence ----
    {
        std::string opening = "([{";
        std::string closing = ")]}";
        std::vector<std::pair<char, std::size_t>> stack;
        for (std::size_t i = 0; i < stripped.size(); ++i) {
            char c = stripped[i];
            if (opening.find(c) != std::string::npos) {
                stack.push_back({c, i});
            } else if (closing.find(c) != std::string::npos) {
                if (stack.empty()) {
                    add(Category::Incoherence, Severity::High, i,
                        std::format("Unmatched closing '{}'", c),
                        "remove-char", i, 0);
                } else {
                    auto [oc, oi] = stack.back();
                    char expected = (oc == '(') ? ')' : (oc == '[') ? ']' : '}';
                    if (expected != c)
                        add(Category::Incoherence, Severity::High, oi,
                            std::format("Mismatched bracket: '{}' opened, '{}' closed",
                                        oc, c));
                    stack.pop_back();
                }
            }
        }
        while (!stack.empty()) {
            auto [oc, oi] = stack.back(); stack.pop_back();
            char closing_c = (oc == '(') ? ')' : (oc == '[') ? ']' : '}';
            add(Category::Incoherence, Severity::High, oi,
                std::format("Unclosed '{}'", oc),
                "append-closers", oi, closing_c);
        }
    }

    // ---- 2. Includes: hallucination (unresolved) or incoherence (dead) ----
    {
        std::vector<std::pair<std::size_t, std::string>> includes;
        std::size_t pos = 0;
        while ((pos = src.find("#include", pos)) != std::string_view::npos) {
            if (stripped[pos] != '#') { pos += 8; continue; }  // inside comment
            std::size_t j = pos + 8;
            while (j < src.size() && (src[j] == ' ' || src[j] == '\t')) ++j;
            if (j < src.size() && src[j] == '"') {
                ++j; std::string path;
                while (j < src.size() && src[j] != '"' && src[j] != '\n') {
                    path += src[j]; ++j;
                }
                if (j < src.size() && src[j] == '"')
                    includes.push_back({pos, path});
            }
            pos += 8;
        }
        for (auto& [p, path] : includes) {
            if (!opts.project_paths.count(path)) {
                add(Category::Hallucination, Severity::High, p,
                    std::format("Include \"{}\" does not resolve to a project file",
                                path));
                continue;
            }
            auto it = opts.provided_by.find(path);
            if (it == opts.provided_by.end()) continue;
            bool used = false;
            for (auto& sym : it->second)
                if (uses_symbol(sv, sym)) { used = true; break; }
            if (!used) {
                add(Category::Incoherence, Severity::Low, p,
                    std::format("Include \"{}\" is never used", path),
                    "remove-line", p, 0);
            }
        }
    }

    // ---- 3. Function definitions + duplicates ----
    std::map<std::string, std::vector<std::size_t>> func_defs;
    {
        int depth = 0;
        for (std::size_t i = 0; i < stripped.size(); ++i) {
            char c = stripped[i];
            if (c == '{') { ++depth; continue; }
            if (c == '}') { --depth; continue; }
            if (depth != 0) continue;
            if (!(std::isalpha(static_cast<unsigned char>(c)) || c == '_')) continue;
            std::size_t j = i;
            while (j < stripped.size() &&
                   (std::isalnum(static_cast<unsigned char>(stripped[j])) ||
                    stripped[j] == '_')) ++j;
            std::string name(stripped.substr(i, j - i));
            if (kKeywords.count(name) || kStdlib.count(name)) { i = j - 1; continue; }
            std::size_t k = j;
            while (k < stripped.size() &&
                   std::isspace(static_cast<unsigned char>(stripped[k]))) ++k;
            if (k < stripped.size() && stripped[k] == '(') {
                int par = 1; std::size_t m = k + 1;
                while (m < stripped.size() && par > 0) {
                    if (stripped[m] == '(') ++par;
                    else if (stripped[m] == ')') --par;
                    ++m;
                }
                while (m < stripped.size() &&
                       std::isspace(static_cast<unsigned char>(stripped[m]))) ++m;
                if (m < stripped.size() && stripped[m] == '{')
                    func_defs[name].push_back(i);
            }
            i = j - 1;
        }
        for (auto& [name, positions] : func_defs) {
            if (positions.size() >= 2) {
                add(Category::Incoherence, Severity::Critical, positions[1],
                    std::format("Duplicate top-level definition of '{}' ({} times)",
                                name, positions.size()));
            }
        }
    }

    // ---- 4. Undefined calls: hallucination ----
    std::set<std::string> declared_names;
    for (auto& [n, _] : func_defs) declared_names.insert(n);
    {
        for (std::size_t i = 0; i < stripped.size(); ++i) {
            char c = stripped[i];
            if (!(std::isalpha(static_cast<unsigned char>(c)) || c == '_')) continue;
            std::size_t j = i;
            while (j < stripped.size() &&
                   (std::isalnum(static_cast<unsigned char>(stripped[j])) ||
                    stripped[j] == '_')) ++j;
            std::string name(stripped.substr(i, j - i));
            if (kKeywords.count(name)) { i = j - 1; continue; }
            std::size_t k = j;
            while (k < stripped.size() &&
                   std::isspace(static_cast<unsigned char>(stripped[k]))) ++k;
            if (k >= stripped.size() || stripped[k] != '(') { i = j - 1; continue; }
            // qualified / member call?  .  ->  ::  ...
            std::size_t p = i;
            while (p > 0 && std::isspace(static_cast<unsigned char>(stripped[p-1]))) --p;
            bool qualified = false;
            if (p >= 1 && stripped[p-1] == '.') qualified = true;
            if (p >= 2 && stripped[p-1] == '>' && stripped[p-2] == '-') qualified = true;
            if (p >= 2 && stripped[p-1] == ':' && stripped[p-2] == ':') qualified = true;
            if (qualified) { i = j - 1; continue; }
            if (declared_names.count(name) || kStdlib.count(name) ||
                opts.project_symbols.count(name)) { i = j - 1; continue; }
            add(Category::Hallucination, Severity::High, i,
                std::format("Call to undefined symbol '{}'", name));
            i = j - 1;
        }
    }

    // ---- 5. Global-variable sabotage ----
    {
        std::set<std::string> globals;
        int depth = 0; std::size_t line_start = 0;
        for (std::size_t i = 0; i <= stripped.size(); ++i) {
            if (i == stripped.size() || stripped[i] == '\n') {
                if (depth == 0) {
                    auto line = trim(std::string_view(stripped).substr(
                                     line_start, i - line_start));
                    if (!line.empty() && line[0] != '#' && line[0] != '/' &&
                        line.find("using ") != 0 && line.find("namespace ") != 0 &&
                        line.find("typedef ") != 0) {
                        auto eq = line.find('=');
                        std::size_t content_end;
                        if (eq != std::string_view::npos) content_end = eq;
                        else if (line.back() == ';') content_end = line.size() - 1;
                        else content_end = std::string_view::npos;
                        if (content_end != std::string_view::npos && content_end > 0) {
                            std::size_t e = content_end;
                            while (e > 0 && std::isspace(
                                     static_cast<unsigned char>(line[e-1]))) --e;
                            std::size_t b = e;
                            while (b > 0 && (std::isalnum(
                                     static_cast<unsigned char>(line[b-1])) ||
                                     line[b-1] == '_')) --b;
                            if (b < e) {
                                std::string g(line.substr(b, e - b));
                                auto head = line.substr(0, content_end);
                                if (head.find('(') == std::string_view::npos)
                                    globals.insert(g);
                            }
                        }
                    }
                }
                line_start = i + 1;
            } else if (stripped[i] == '{') ++depth;
            else if (stripped[i] == '}') --depth;
        }
        for (auto& g : globals) {
            std::vector<std::size_t> pos;
            std::size_t p = 0;
            while ((p = stripped.find(g, p)) != std::string::npos) {
                bool left_ok  = (p == 0) ||
                    !(std::isalnum(static_cast<unsigned char>(stripped[p-1])) ||
                      stripped[p-1] == '_');
                bool right_ok = (p + g.size() >= stripped.size()) ||
                    !(std::isalnum(static_cast<unsigned char>(
                        stripped[p + g.size()])) || stripped[p + g.size()] == '_');
                if (left_ok && right_ok) pos.push_back(p);
                p += g.size();
            }
            if (pos.size() < 2) continue;
            for (std::size_t q : pos | std::views::drop(1)) {
                std::size_t t = q + g.size();
                while (t < stripped.size() &&
                       std::isspace(static_cast<unsigned char>(stripped[t]))) ++t;
                std::string_view tail(stripped.data() + t,
                    std::min<std::size_t>(4, stripped.size() - t));
                bool mut = false;
                if (tail.starts_with("++") || tail.starts_with("--")) mut = true;
                else if (tail.starts_with("=") && !tail.starts_with("==")) mut = true;
                else if (tail.starts_with(".pus") || tail.starts_with(".emp") ||
                         tail.starts_with(".app") || tail.starts_with(".ins") ||
                         tail.starts_with(".era") || tail.starts_with(".cle"))
                    mut = true;
                if (mut) {
                    add(Category::Sabotage, Severity::High, q,
                        std::format("Global mutation: '{}' modified without a lock "
                                    "or ownership boundary", g));
                    break;
                }
            }
        }
    }

    // ---- 6. Raw 'new' sabotage ----
    {
        std::size_t p = 0;
        while ((p = stripped.find("new", p)) != std::string::npos) {
            bool left_ok  = (p == 0) ||
                !(std::isalnum(static_cast<unsigned char>(stripped[p-1])) ||
                  stripped[p-1] == '_');
            std::size_t a = p + 3;
            bool right_ok = a >= stripped.size() ||
                !(std::isalnum(static_cast<unsigned char>(stripped[a])) ||
                  stripped[a] == '_');
            if (left_ok && right_ok) {
                add(Category::Sabotage, Severity::High, p,
                    "Raw 'new' without matching 'delete' (prefer smart pointers)");
                p = a;
            } else p += 3;
        }
    }

    // ---- 7. Unsafe C APIs: sabotage ----
    {
        for (std::size_t i = 0; i < stripped.size(); ++i) {
            char c = stripped[i];
            if (!(std::isalpha(static_cast<unsigned char>(c)) || c == '_')) continue;
            std::size_t j = i;
            while (j < stripped.size() &&
                   (std::isalnum(static_cast<unsigned char>(stripped[j])) ||
                    stripped[j] == '_')) ++j;
            std::string name(stripped.substr(i, j - i));
            std::size_t k = j;
            while (k < stripped.size() &&
                   std::isspace(static_cast<unsigned char>(stripped[k]))) ++k;
            if (k < stripped.size() && stripped[k] == '(' &&
                kUnsafeAPIs.count(name)) {
                add(Category::Sabotage, Severity::High, i,
                    std::format("Unsafe C API call: '{}'", name));
            }
            i = j - 1;
        }
    }

    // ---- 8. Dedupe + sort ----
    std::vector<Finding> dedup;
    std::set<std::tuple<int, int, std::size_t, std::string>> seen;
    for (auto& f : findings) {
        auto key = std::make_tuple(int(f.category), int(f.severity),
                                   f.line, f.message);
        if (seen.insert(key).second) dedup.push_back(f);
    }
    std::ranges::sort(dedup, [](const Finding& a, const Finding& b) {
        auto rank = [](Severity s) {
            switch (s) {
                case Severity::Critical: return 0;
                case Severity::High:     return 1;
                case Severity::Medium:   return 2;
                case Severity::Low:      return 3;
            }
            return 4;
        };
        if (rank(a.severity) != rank(b.severity))
            return rank(a.severity) < rank(b.severity);
        return a.line < b.line;
    });
    return dedup;
}

// ================================================================
// R6 — APPLY FIX (mechanical, reversible corrections only)
// ================================================================
std::expected<std::string, std::string>
apply_fix(const Finding& f, std::string_view src) {
    if (f.fix_kind == "remove-char") {
        std::string out_s(src);
        out_s.erase(f.fix_index, 1);
        return out_s;
    }
    if (f.fix_kind == "append-closers") {
        std::string out_s(src);
        out_s += f.fix_char;
        return out_s;
    }
    if (f.fix_kind == "remove-line") {
        std::size_t start = 0;
        for (std::size_t i = 1; i < f.line; ++i) {
            auto p = src.find('\n', start);
            if (p == std::string_view::npos)
                return std::unexpected("line out of range");
            start = p + 1;
        }
        auto end = src.find('\n', start);
        std::string out_s(src.substr(0, start));
        if (end != std::string_view::npos) out_s += src.substr(end + 1);
        return out_s;
    }
    return std::unexpected(std::format("no mechanical fix for {}", f.id));
}

// ================================================================
// R7 — MASTER PROMPT GENERATOR
// ================================================================
std::string build_master_prompt(const std::vector<Finding>& findings,
                                std::string_view src, int iteration) {
    std::string manifest;
    if (findings.empty()) manifest = "- (no findings)\n";
    else for (auto& f : findings)
        manifest += std::format(
            "- id: {}\n  category: {}\n  severity: {}\n  location: line {}, col {}\n"
            "  message: {}\n  evidence: {}\n",
            f.id, to_str(f.category), to_str(f.severity),
            f.line, f.col, f.message, f.evidence);

    int c = 0, h = 0, m = 0, l = 0;
    for (auto& f : findings) switch (f.severity) {
        case Severity::Critical: ++c; break;
        case Severity::High:     ++h; break;
        case Severity::Medium:   ++m; break;
        case Severity::Low:      ++l; break;
    }

    return std::format(R"MASTER(# MASTER CORRECTION PROMPT — AGENT-DEBUGGER-CPP0
# version 1.0 · deterministic · evidence-bound

## ROLE
You are AGENT-DEBUGGER-CPP0. You repair C++23 code using ONLY evidence
in the telemetry manifest below. You do not invent headers, symbols,
or APIs. If evidence is missing, ask instead of guessing.

## LAWS
L1  Observe before edit. No patch without a finding id and a line number.
L2  One finding → one minimal diff. Never touch unrelated lines.
L3  Never add a global mutable variable, a raw 'new', an unsafe C API
    (strcpy/malloc/system/...), or a lifetime-leaking thread without a
    joining plan. Quote the authorizing finding.
L4  Never delete a declaration unless the manifest proves it is unused.
L5  After every patch, re-run the analyzer and report the new counts.
L6  If the same finding id survives 3 iterations, emit
    ESCALATE: <id> reason=<short> and stop.
L7  If a patch needs a symbol the manifest does not contain, emit
    NEED_EVIDENCE: <symbol> and stop.
L8  Output must be machine-parseable: one block per finding, fields in
    fixed order, no prose outside the blocks.

## PIPELINE (severity order: critical → high → medium → low)
REPRODUCE  quote the exact line + evidence from the manifest
CLASSIFY   hallucination | sabotage | incoherence
PATCH      unified diff, ±3 lines context, one hunk
VERIFY     name the exact analyzer check that must now pass
COMMIT     fix(<category>): <finding-id> — <≤60 char summary>

## MANIFEST ({} findings)
{}
## SOURCE UNDER REPAIR
{}
## ITERATION
iteration: {} / 3

## OUTPUT FORMAT
### FINDING <id>
REPRODUCE: <line>: <evidence>
CLASSIFY: <category> (<severity>)
PATCH:
```diff
...
```

VERIFY: <check>
COMMIT: fix(<category>): <id> — <summary>

TELEMETRY SUMMARY

critical={} high={} medium={} low={} · iteration={}
)MASTER",
findings.size(), manifest, numbered_source(src), iteration,
c, h, m, l, iteration);
}

// ================================================= co
// R8 — PIPELINE ORCHESTRATION + REPORTING
// ================================================================
void print_findings(const std::vector<Finding>& fs) {
    out("\n=== FINDINGS ({}) ===\n", fs.size());
    if (fs.empty()) { out("  (none)\n"); return; }
    for (auto& f : fs) {
        out("  [{}] {:13} {:8} L{}:{}\n", f.id, to_str(f.category),
            to_str(f.severity), f.line, f.col);
        out("       {}\n", f.message);
        out("       | {}\n", f.evidence);
        if (!f.fix_kind.empty() && f.fix_kind != "manual")
            out("       fix: {}\n", f.fix_kind);
    }
}

void log_summary(const std::vector<Finding>& fs) {
    int c = 0, h = 0, m = 0, l = 0;
    for (auto& f : fs) switch (f.severity) {
        case Severity::Critical: ++c; break;
        case Severity::High:     ++h; break;
        case Severity::Medium:   ++m; break;
        case Severity::Low:      ++l; break;
    }
    Telemetry::instance().log(Level::Info, "analysis.complete",
        std::format("critical={} high={} medium={} low={}", c, h, m, l));
}

int main() {
    auto& T = Telemetry::instance();
    T.log(Level::Info, "workbench.boot", "c++23 reference workbench ready");

    auto project = make_project();
    AnalyzeOptions opts;
    for (auto& pf : project) {
        opts.project_paths.insert(pf.path);
        for (auto& s : pf.provides) opts.project_symbols.insert(s);
        opts.provided_by[pf.path] = pf.provides;
    }

    std::string src(kBuggySource);
    T.log(Level::Info, "source.loaded", std::format("bytes={}", src.size()));

    int iteration = 0;
    auto findings = analyze(src, opts);
    ++iteration;
    log_summary(findings);
    print_findings(findings);

    // Apply first mechanical fix if any
    for (auto& f : findings) {
        if (f.fix_kind != "manual" && !f.fix_kind.empty()) {
            auto res = apply_fix(f, src);
            if (res) {
                src = *res;
                T.log(Level::Ok, "fix.applied",
                      std::format("{} {}", f.id, f.fix_kind));
                findings = analyze(src, opts);
                ++iteration;
                log_summary(findings);
                print_findings(findings);
                break;
            }
        }
    }

    // Emit master prompt
    out("\n=== MASTER CORRECTION PROMPT ===\n");
    out("{}", build_master_prompt(findings, src, iteration));

    // Clean reference check
    auto clean_findings = analyze(kCleanSource, opts);
    T.log(Level::Ok, "clean.reference.result",
          std::format("findings={}", clean_findings.size()));
    if (clean_findings.empty())
        out("\nClean reference source: zero findings ✓\n");
    else
        print_findings(clean_findings);

    return 0;
}
