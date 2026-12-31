"""Repeat source-only queries in reverse order in a fresh process."""

import argparse
from pathlib import Path
from unittest.mock import patch
from . import fresh268


def reverse_queries(batch):
    return reversed(list(forward(batch)))


forward = fresh268.queries

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "rules", "links", "court", "supplement", "source", "out"):
        p.add_argument(name, type=Path)
    with patch.object(fresh268, "queries", reverse_queries):
        fresh268.replay(**vars(p.parse_args()))
