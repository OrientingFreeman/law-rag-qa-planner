"""Allocate full authority units against the actual rendered question, including chat tokens."""

from .exam_live import digest, prompt


def render(row, hits, sources, day):
    if not hits:
        return prompt(row)
    citations = "\n".join(f"[{h['ref']}] {sources[h['id']].text}" for h in hits)
    head = (
        f"{day} 기준 검색 자료입니다. 관련된 부분만 참고하고 예외와 적용 범위를 확인하세요.\n"
        f"{citations}\n\n문제\n" + row[0]
    )
    return prompt([head, *row[1:]])


def pack(row, day, sources, rankings, token_count, *, context=3072, reserve=32, extra=850):
    """One passage per claim, sharing duplicates. Prefer wider coverage before marginal score."""
    base = token_count(prompt(row))
    ceiling = min(context - reserve, base + extra)
    if base > ceiling or min(base, reserve, extra) <= 0:
        raise ValueError("question exceeds model budget")
    selected = {}
    costs = {}
    candidates = {}
    for i, ranked in enumerate(rankings):
        for score, k in ranked[:3]:
            u = sources[k]
            if u.day > day or "<|" in u.text + u.ref or not u.text.strip():
                raise ValueError("invalid authority")
            key = (u.ref, u.day, digest(u.text))
            costs.setdefault(key, token_count(u.text) + 1)
            hit = dict(id=k, day=u.day, hash=key[-1], ref=u.ref, score=score)
            c = candidates.setdefault(key, dict(hit=hit, claims={}))
            if score > c["hit"]["score"]:
                c["hit"] = hit
            c["claims"][i] = max(score, c["claims"].get(i, 0))

    def hits():
        return sorted((candidates[k]["hit"] for k in selected), key=lambda h: h["id"])

    pending = set(range(len(rankings)))
    assigned = {}
    rejected = set()
    while pending:
        choices = []
        for key, c in candidates.items():
            represented = pending & c["claims"].keys()
            if represented and key not in rejected:
                score = sum(c["claims"][i] for i in sorted(represented))
                # Prefer concise alternatives when several claims compete for context.
                choices.append((score / (1 + costs[key] / extra), key))
        if not choices:
            break
        _, key = max(choices)
        selected[key] = True
        if token_count(render(row, hits(), sources, day)) > ceiling:
            rejected.add(key)
            del selected[key]
            continue
        for i in pending.intersection(candidates[key]["claims"]):
            assigned[i] = candidates[key]["hit"]["id"]
        pending.difference_update(assigned)
    final = hits()
    return dict(
        hits=final,
        assigned=assigned,
        base_tokens=base,
        ceiling=ceiling,
        used_tokens=token_count(render(row, final, sources, day)),
        excluded=len(rejected),
    )
