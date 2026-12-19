import sys, tempfile, json, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import agent_debugger_rattle as h
import alacarte as ac, catalog, textlib
from crypto_rules import analyze_crypto
from project_check import ProjectCheck
from test_alacarte import Fake, reply, W

BAD = '''#include "pqc/poly.hpp"
void compress(Poly& a, std::uint8_t* out) {
    for (int i = 0; i < 256; i++) {
        std::uint32_t t = ((std::uint32_t(a[i]) << 11) + 1664) / 3329;
        std::uint32_t u = a[i] % Q;
        if ((t >> 3) & 1) { out[i] = 1; }
    }
}
bool eq(const std::uint8_t* a, const std::uint8_t* b) { return memcmp(a, b, 32) == 0; }
bool eq2(const std::uint8_t* a, const std::uint8_t* b) {
    for (int i = 0; i < 32; i++) { if (a[i] != b[i]) return false; }
    return true;
}
void k() { auto* p = new int[4]; int r = rand(); }
'''
GOOD = '''void f(Poly& a, const std::uint8_t* in, std::size_t n) {
    if (n < 384) { return; }
    for (std::size_t i = 0; i < N / 2; ++i) { a[i] = (a[i] * 4) / 8; }
    auto idx = n % 64; auto w = n / 256;
}
'''

def test_crypto_rules_catch_known_bad_patterns():
    rules = {f.rule for f in analyze_crypto(BAD, "src/poly.cpp")}
    assert {"ct-div", "ct-branch", "ct-memcmp", "ct-early-exit", "ct-heap", "ct-rand"} <= rules, rules
    divs = [f for f in analyze_crypto(BAD, "src/poly.cpp") if f.rule == "ct-div"]
    assert {f.line for f in divs} == {4, 5}                 # both the /3329 and the % Q line

def test_crypto_rules_stay_quiet_on_safe_code():
    assert analyze_crypto(GOOD, "src/poly.cpp") == []        # public length checks, power-of-two divisors

def test_tests_dir_is_not_flagged_for_heap_or_branches():
    assert not [f for f in analyze_crypto("auto v = std::vector<int>{};\nif (a[0] == 1) {}", "tests/test_x.cpp")]

def mini_project(d: Path):
    (d / "src").mkdir(parents=True)
    (d / "CMakeLists.txt").write_text("""cmake_minimum_required(VERSION 3.16)
project(mini CXX)
enable_testing()
add_library(core src/core.cpp)
add_executable(t_add tests/t_add.cpp)  
target_link_libraries(t_add core)
add_test(NAME add COMMAND t_add)
add_executable(t_broken tests/t_broken.cpp)
add_test(NAME broken COMMAND t_broken)
""")
    (d / "tests").mkdir()
    (d / "src/core.cpp").write_text("int add(int a, int b) { return a + b; }\n")
    (d / "tests/t_add.cpp").write_text("int add(int,int);\nint main(){ return add(2,3)==5 ? 0 : 1; }\n")
    (d / "tests/t_broken.cpp").write_text("int main(){ return 1; }\n")      # fails at baseline, on purpose

def test_project_check_isolated_baseline_aware():
    d = Path(tempfile.mkdtemp()) / "mini"; mini_project(d)
    pc = ProjectCheck(d, timeout=300)
    ok, note = pc.verify("src/core.cpp", "int add(int a, int b) { return b + a; }\n")
    assert ok, note and "broken" not in note.split("regress")[0]
    ok, note = pc.verify("src/core.cpp", "int add(int a, int b) { return a - b; }\n")
    assert not ok and "add" in note                                        # regression caught
    ok, note = pc.verify("src/core.cpp", "int add(int a, int b) { return ; }\n")
    assert not ok and "build" in note
    assert (d / "src/core.cpp").read_text() == "int add(int a, int b) { return a + b; }\n"   # live tree untouched
    assert not (d / "build").exists()

def test_crypto_fix_end_to_end_with_project_check():
    d = Path(tempfile.mkdtemp()) / "mini"; mini_project(d)
    f = d / "src/core.cpp"
    f.write_text("int add(int a, int b) { return (a + b) % 3329 + (a + b) / 3329 * 3329; }\n")
    (d / "tests/t_add.cpp").write_text("int add(int,int);\nint main(){ return add(2,3)==5 ? 0 : 1; }\n")
    src = f.read_text()
    fixed = "int add(int a, int b) { return a + b; }\n"
    import difflib
    diff = "\n".join(difflib.unified_diff(src.split("\n"), fixed.split("\n"), lineterm="", n=3))
    o = ac.cmd_fix(f, "C1", textlib.Library(), "claude", None, W, client=Fake(reply(diff)), profile="crypto",
                   project=ProjectCheck(d, timeout=300), rel="src/core.cpp")
    assert o.ok, o.problems
    assert "baseline" in o.project

CAT = """### Security & Privacy

* [A Graduate Course in Applied Cryptography](https://toc.cryptobook.us)
* [Crypto 101](https://www.crypto101.io/Crypto101.pdf) - Laurens Van Houtven (PDF)
* [Cryptography](https://en.wikibooks.org/wiki/Cryptography) - Wikibooks (HTML) *( :construction: in process)*
"""

def test_catalog_parses_and_flags_direct_files():
    d = Path(tempfile.mkdtemp()); (d / "free-programming-books-subjects.md").write_text(CAT)
    rows = catalog.build(d, {"en"})
    assert [r["format"] for r in rows] == ["", "PDF", "HTML"] and rows[1]["author"] == "Laurens Van Houtven"
    assert rows[2]["in_process"] and rows[0]["section"] == "Security & Privacy"
    assert [catalog.is_direct(r) for r in rows] == [False, True, False]
    assert catalog.select(rows, fmt="pdf")[0]["title"] == "Crypto 101"

def test_fetch_never_downloads_landing_pages():
    d = Path(tempfile.mkdtemp()); (d / "free-programming-books-subjects.md").write_text(CAT)
    rows = [r for r in catalog.build(d, {"en"}) if r["format"] != "PDF"]
    res = catalog.fetch(rows, d / "out", 0)
    assert res["ok"] == [] and len(res["skipped_landing_page"]) == 2

def test_license_gate_blocks_unknown_and_sa():
    d = Path(tempfile.mkdtemp()); p = d / "b.md"; p.write_text("# T\nconstant time comparison of tags\n")
    L = textlib.Library()
    for name, lic in [("a", "CC-BY"), ("b", None), ("c", "cc-by-sa"), ("d", "CC BY-NC"), ("e", "public domain")]:
        L.add_book(name, [p], lic)
    ok = {b for b in L.books() if L.train_ok(b)}
    assert ok == {"a", "e"}
    assert {x.book for _, x in L.search("constant time", 9, train_only=True)} == {"a", "e"}
    L.save(d / "l.json"); assert textlib.Library.load(d / "l.json").train_ok("a")

def test_epub_spine_order():
    d = Path(tempfile.mkdtemp()); p = d / "b.epub"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="O/c.opf"/></rootfiles></container>')
        z.writestr("O/c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
        z.writestr("O/a.xhtml", "<html><body><h1>Second</h1></body></html>")
        z.writestr("O/b.xhtml", "<html><body><h1>First</h1></body></html>")
    t = textlib.load_text(p); assert t.index("First") < t.index("Second")

def test_guards_refuse_uncleared_model_and_data():
    sys.path.insert(0, str(Path(__file__).parent.parent / "training"))
    import guard
    assert "ok" in guard.check_model("Qwen/Qwen2.5-Coder-1.5B-Instruct")
    for bad in ("openbmb/MiniCPM5-2B", "some/unknown-model"):
        try: guard.check_model(bad)
        except SystemExit: pass
        else: raise AssertionError(bad)
    assert "WARNING" in guard.check_model("some/unknown-model", allow_unlisted=True)
    d = Path(tempfile.mkdtemp()); j = d / "x.jsonl"; j.write_text("")
    try: guard.check_data(j)                       # no manifest -> refuse
    except SystemExit: pass
    else: raise AssertionError("data without manifest accepted")
    (d / "x.manifest.json").write_text(json.dumps({"rows": 1, "books_used": {"b": {"license": "unknown", "train_ok": False}}}))
    try: guard.check_data(j)
    except SystemExit: pass
    else: raise AssertionError("unlicensed book accepted")

def test_sft_rows_only_use_licensed_books():
    import sft_export
    L = textlib.Library(); p = Path(tempfile.mkdtemp()) / "b.md"
    p.write_text("# Globals\nglobal mutable state is shared; avoid it\n")
    L.add_book("ok", [p], "cc-by"); L.add_book("nope", [p], "all rights reserved")
    used = set(); rows = list(sft_export.rows(L, 20, 1, used))
    assert rows and used == {"ok"} and all("[nope#" not in r["prompt"] for r in rows)

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
    print("all ok")
