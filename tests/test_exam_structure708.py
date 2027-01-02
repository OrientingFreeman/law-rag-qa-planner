import pytest
from tools import measure708 as study


def test_no_incomplete_baseline():
    with pytest.raises(ValueError):
        study.baseline([])
