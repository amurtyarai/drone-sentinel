from core import parse, keyword_parse
CASES = [("A blue truck at the gate", ["truck"]), ("No person is visible at the gate", []), ("An empty car park", []),
 ("A delivery lorry reverses in", ["truck"]), ("Someone crouches behind the bins", ["person"]), ("Two men near a van", ["person","van"])]
for name, fn in [("keyword", keyword_parse), ("llm", lambda t: parse(t)[0])]:
    res = [(parse(t)[1], sorted({o["kind"] for o in fn(t)["objects"]})) for t, _ in CASES]
    if name == "llm" and any(e != "llm" for e, _ in res): print("llm: not run (no key or call failed)"); continue
    print(name, sum(r == sorted(w) for (_, r), (_, w) in zip(res, CASES)), "/", len(CASES))
