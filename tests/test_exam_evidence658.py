import pytest
from tools.measure658 import verify


def test_reject_incomplete_or_duplicated_population():
    for rows in ([], [dict(claim="A")] * 42):
        with pytest.raises(ValueError):
            verify(rows)
