"""Read only earlier national procedure questions from the local Legal Choices archive."""

import sqlite3
from contextlib import closing
from law_rag.reasoning.exam_ranker import Ranker, polarity
from law_rag.reasoning.exam_evaluation import SUBJECT
from tools.exam_holdout import Exclusions


def examples_before(path, year, rows):
    mask = Exclusions.from_claims(claim for row in rows for claim in row[1:])
    examples = []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        for qid, stem, key in db.execute(
            """
        SELECT q.id,q.stem,k.answer FROM questions q JOIN ranked_papers p ON q.paper_id=p.id
        JOIN original_keys k ON k.question_id=q.id
        WHERE p.subject=? AND p.priority=1 AND p.code='08' AND p.year<? AND q.ready=1
        AND coalesce(q.extra,'')='' AND coalesce(q.passage,'')='' AND k.source in ('사이트','정답표')
        AND coalesce(k.crosscheck,'')!='불일치' AND coalesce(k.conflict,'')!='1'
        ORDER BY p.year,q.id""",
            (SUBJECT, year),
        ):
            direction = polarity(stem)
            if direction is None or key not in ("1", "2", "3", "4"):
                continue
            pairs = list(
                db.execute(
                    "SELECT position,body FROM options WHERE question_id=? ORDER BY position",
                    (qid,),
                )
            )
            if [i for i, t in pairs] != [1, 2, 3, 4] or any(
                not t or mask.overlaps(t) for i, t in pairs
            ):
                continue
            examples.append(
                ([t for i, t in pairs], [(i == int(key)) == direction for i, t in pairs])
            )
    return examples


def train(path, year, rows):
    return Ranker(examples_before(path, year, rows))
