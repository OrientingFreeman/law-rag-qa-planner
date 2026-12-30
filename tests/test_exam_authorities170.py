from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_all_claims import complete
from law_rag.reasoning.exam_composite import Split


def c(name, v):
    return dict(
        label=name,
        state={True: "TRUE", False: "FALSE", None: "UNKNOWN"}[v],
        proofs=[dict(ids=["ref"], hashes=["hash"], truth=v)] if v is not None else [],
    )


def test_even_a_unique_choice_requires_every_supported_position():
    layout = Split(
        "single",
        tuple("ABCD"),
        tuple("abcd"),
        tuple(tuple(i == j for j in range(4)) for i in range(4)),
    )
    values = [True, False, False, None]
    assert layout.feasible(values) == [1]
    checks = [c(k, v) for k, v in zip("ABCD", values)]
    assert complete(layout, checks) is None
    checks[-1] = c("D", False)
    assert complete(layout, checks) == 1
    assert complete(layout, checks, True) is None
    checks[-1]["proofs"] = []
    assert complete(layout, checks) is None
    with pytest.raises(ValueError):
        complete(layout, checks[::-1])


def test_count_not_inferred_from_ranges():
    layout = Split("count", tuple("ABC"), tuple("abc"), (0, 1, 2, 3))
    assert complete(layout, [c("A", True), c("B", False), c("C", False)]) == 2
    assert complete(layout, [c("A", True), c("B", False), c("C", None)]) is None
