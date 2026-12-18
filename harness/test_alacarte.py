import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import agent_debugger_rattle as h
import alacarte as ac
from textlib import Library, chunk, tokens

SRC = h.SAMPLE.read_text()
BOOK = """# Safe strings
## Bounded copies
Never call strcpy with an unbounded destination. Pass the destination capacity and use strncpy,
then terminate the buffer yourself.

```cpp
std::strncpy(dst, src, cap - 1);
dst[cap - 1] = '\\0';
```

## Includes
Every include must resolve to a header that exists in the project.
# Ownership
Prefer values over raw new. A raw new with no owner leaks.
"""

class Fake:
    """Stand-in for the Anthropic client; records the system prompt it was given."""
    def __init__(self, reply): self.reply, self.system = reply, None; self.messages = self
    def create(self, **kw):
        self.system = kw["system"]
        B = type("B", (), {}); b = B(); b.type = "text"; b.text = self.reply
        return type("M", (), {"content": [b]})()

def lib():
    L = Library(); d = Path(tempfile.mkdtemp()); (d / "safe.md").write_text(BOOK); L.add_book("safe", [d / "safe.md"]); return L

def sample(tmp=None):
    d = Path(tempfile.mkdtemp()); p = d / "x.cpp"; p.write_text(SRC); return p

def diff_for(new):
    return "\n".join(__import__("difflib").unified_diff(SRC.split("\n"), new.split("\n"), lineterm="", n=3))

def reply(diff, cites="none", contract=""):
    c = f"CONTRACT:\n```rattle\n{contract}\n```\n" if contract else ""
    return f"### CHANGE\nPATCH:\n```diff\n{diff}\n```\n{c}CITES: {cites}\n"

W = Path(tempfile.mkdtemp())

def test_chunker_keeps_fences_and_headings():
    ps = chunk("b", "f", BOOK)
    assert any("strncpy" in p.text and "dst[cap - 1]" in p.text for p in ps)      # fence intact
    assert any(p.heading == "Safe strings > Bounded copies" for p in ps)

def test_search_finds_the_right_passage():
    hit = lib().search("strcpy buffer capacity", 1)[0][1]
    assert "strncpy" in hit.text and hit.id.startswith("safe#")

def test_tokens_split_identifiers():
    assert {"get", "elem", "get_elem"} <= set(tokens("get_elem?")) and "camel" in tokens("camelCase")

def test_library_roundtrip(tmp=Path(tempfile.mkdtemp())):
    L = lib(); L.save(tmp / "l.json"); assert Library.load(tmp / "l.json").books() == {"safe": len(L.passages)}

def test_fix_offline_validates():
    o = ac.cmd_fix(sample(), "I1", lib(), "offline", None, W)   # I1 = stray brace (critical, first)
    assert o.ok and o.new_src != SRC, o.problems

def test_fix_claude_prompt_contains_passages_and_cites_check():
    p = sample(); f = next(x for x in h.analyze(SRC) if x.rule == "unsafe-c")
    new = SRC.replace("strcpy(dst, src);", "std::strncpy(dst, src, 63);")
    cl = Fake(reply(diff_for(new), "safe#0"))
    L = lib(); cites = next(iter(L.search("strcpy", 1)))[1].id
    cl = Fake(reply(diff_for(new), cites))
    o = ac.cmd_fix(p, f.id, L, "claude", None, W, client=cl)
    assert o.ok, o.problems
    assert cites in cl.system and "Bounded copies" in cl.system          # passage really shown to the model

def test_fabricated_citation_is_rejected():
    f = next(x for x in h.analyze(SRC) if x.rule == "unsafe-c")
    new = SRC.replace("strcpy(dst, src);", "std::strncpy(dst, src, 63);")
    o = ac.cmd_fix(sample(), f.id, lib(), "claude", None, W, client=Fake(reply(diff_for(new), "made_up#99")))
    assert not o.ok and any("not provided" in x for x in o.problems)

def test_patch_that_adds_a_finding_is_rejected():
    f = next(x for x in h.analyze(SRC) if x.rule == "include")
    new = SRC.replace('#include "does_not_exist.hpp"', '#include "also_missing.hpp"')
    o = ac.cmd_fix(sample(), f.id, lib(), "claude", None, W, client=Fake(reply(diff_for(new))))
    assert not o.ok and any("introduces new findings" in x for x in o.problems)

def test_patch_that_leaves_target_is_rejected():
    f = next(x for x in h.analyze(SRC) if x.rule == "include")
    new = SRC.replace("#include <cstring>", "#include <cstring>\n// nothing")
    o = ac.cmd_fix(sample(), f.id, lib(), "claude", None, W, client=Fake(reply(diff_for(new))))
    assert not o.ok and any("still present" in x for x in o.problems)

def test_wrong_line_numbers_still_apply():
    d = diff_for(SRC.replace("#include <cstring>\n", "")).replace("@@ -1,", "@@ -40,")
    assert h.apply_unified_diff(SRC, d) == SRC.replace("#include <cstring>\n", "")

def test_hallucinated_context_is_rejected():
    o = ac.cmd_fix(sample(), "H1", lib(), "claude", None, W, client=Fake(reply("@@ -1,1 +1,1 @@\n-int nothing_like_this;\n+int x;")))
    assert not o.ok and any("does not" in x for x in o.problems)

def test_need_evidence_stops():
    o = ac.cmd_fix(sample(), "H1", lib(), "claude", None, W, client=Fake("NEED_EVIDENCE: fetch_user"))
    assert not o.ok and o.summary.endswith("NEED_EVIDENCE: fetch_user")

def test_change_needs_a_model_and_validates():
    p = sample()
    assert not ac.cmd_change(p, "x", lib(), "offline").ok
    new = SRC.replace("kTimeoutMs", "kTimeoutMs")  # no-op
    new = SRC.replace("int main() {", "int helper() { return 1; }\n\nint main() {")
    o = ac.cmd_change(p, "add helper returning 1", lib(), "claude", client=Fake(reply(diff_for(new), "none")), work=W)
    assert o.ok, o.problems          # helper() is defined, so no new findings

def test_apply_writes_backup():
    p = sample(); o = ac.cmd_fix(p, "I1", lib(), "offline", None, W); ac.apply_outcome(p, o)
    assert Path(str(p) + ".orig").read_text() == SRC and p.read_text() == o.new_src

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
