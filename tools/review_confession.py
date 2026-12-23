"""Offline review of voluntariness and corroboration."""

from law_rag.reasoning.confession import Statement, assess
from law_rag.reasoning.confession_choices import audit, compare_pilot
from .evidence_cli import run


def main():
    run("자백배제·보강법칙 검토 및 기출 쟁점 후보 생성", Statement, assess, audit, compare_pilot)


if __name__ == "__main__":
    main()
