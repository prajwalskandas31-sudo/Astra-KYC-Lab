"""The text NLU benchmark is a regression gate: every case must keep passing (tools/benchmark_nlu.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import benchmark_nlu  # noqa: E402


def test_every_benchmark_case_passes():
    r = benchmark_nlu.run()
    assert r["fails"] == [], r["fails"]


def test_benchmark_covers_the_safety_intents_in_each_main_language():
    kinds = {(lang, kind) for lang, kind, _, _ in benchmark_nlu.CASES}
    for lang in ("en", "hi", "kn", "ta", "te"):
        assert (lang, "stop") in kinds and (lang, "callback") in kinds, lang
