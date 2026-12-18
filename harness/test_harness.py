import difflib, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import agent_debugger_rattle as h

SRC = h.SAMPLE.read_text()

def test_analyzer_finds_all_classes():
    fs = h.analyze(SRC)
    assert {f.category for f in fs} == {"hallucination", "sabotage", "incoherence"}
    assert {f.rule for f in fs} >= {"include", "symbol", "global-decl", "global-use",
                                    "duplicate", "unsafe-c", "raw-new", "brace"}

def test_clean_source_has_no_findings():
    clean = (h.ROOT / "workbench/examples/clean_sample.js")  # JS sample is not C++; use inline
    assert h.analyze('#include "state.hpp"\nState f(int id) {\n    State s;\n    save_state(s);\n    return s;\n}\n') == []

def test_diff_roundtrip():
    new = SRC.replace("#include <cstring>\n", "")
    diff = "\n".join(difflib.unified_diff(SRC.split("\n"), new.split("\n"), lineterm="", n=3))
    assert h.apply_unified_diff(SRC, diff) == new

def test_diff_mismatch_rejected():
    bad = "@@ -1,1 +1,1 @@\n-nope\n+x"
    try:
        h.apply_unified_diff(SRC, bad)
    except ValueError:
        return
    raise AssertionError("expected ValueError")

def test_offline_run_never_invents_symbols(tmp_path=Path("/tmp/rattle-test-work")):
    out = h.run(SRC, True, 3, None, tmp_path)
    rest = h.analyze(out)
    assert [f.rule for f in rest] == ["symbol"]          # fetch_user stays: NEED_EVIDENCE (L8)
    assert "fetch_user" in out and "strcpy" not in out and "g_counter" not in out

def test_gate_never_passes_without_bazel(tmp_path=Path("/tmp/rattle-test-work")):
    v, _ = h.RattleGate(None, tmp_path).check("t", "#[total]\npub fn f() {}")
    assert v == "UNAVAILABLE"

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
