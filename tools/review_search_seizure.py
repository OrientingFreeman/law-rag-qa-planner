"""Offline review of search and seizure procedure."""

from law_rag.reasoning.search_seizure import Seizure, assess
from law_rag.reasoning.search_seizure_choices import audit, compare_pilot
from .evidence_cli import run


def main():
    run("압수·수색과 영장주의 검토 및 기출 쟁점 후보 생성", Seizure, assess, audit, compare_pilot)


if __name__ == "__main__":
    main()
