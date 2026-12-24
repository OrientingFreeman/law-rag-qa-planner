"""Offline evidence consent, impeachment and playback review."""

from law_rag.reasoning.agreement import Use, assess
from law_rag.reasoning.agreement_choices import audit, compare_pilot
from .evidence_cli import run


def main():
    run("증거동의·탄핵증거 검토 및 기출 쟁점 후보 생성", Use, assess, audit, compare_pilot)


if __name__ == "__main__":
    main()
