"""Offline collection review and Legal Choices issue triage."""

from law_rag.reasoning.exclusion import Collection, assess
from law_rag.reasoning.exclusion_choices import audit, compare_pilot
from .evidence_cli import run


def main():
    run("위법수집증거 검토 및 기출 쟁점 후보 생성", Collection, assess, audit, compare_pilot)


if __name__ == "__main__":
    main()
