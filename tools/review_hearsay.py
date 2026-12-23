from law_rag.reasoning.hearsay import StatementUse, assess
from law_rag.reasoning.hearsay_choices import audit, compare_pilot
from .evidence_cli import run


def main():
    run("전문법칙 조건 검토 및 기출 쟁점 후보 생성", StatementUse, assess, audit, compare_pilot)


if __name__ == "__main__":
    main()
