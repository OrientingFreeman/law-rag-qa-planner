"""Run without Qwen. An abstention never borrows a vote from another arm."""

from .exam_authority_scope import describe
from .exam_chains import Chains
from .exam_decisions import layout_for, shared_case, category, binary_subject, constrain
from .exam_independent import CounterIndex, update
from .exam_opposition import OppositionIndex
from .exam_live import digest


class RuleRun:
    def __init__(self, engine):
        self.engine = engine
        self.chains = Chains(CounterIndex(engine))
        self.scope = OppositionIndex(engine)

    def analyse(self, row, record):
        layout = layout_for(row)
        stem = row[0].partition("?")[0]
        shared = shared_case(row[0])
        relative = "가장" in stem
        if shared:
            stem = shared + " " + stem
        checks = []
        for label, text, opt in zip(layout.labels, layout.claims, record["options"], strict=True):
            if opt["label"] != label or opt["candidate"] in opt["blocked"]:
                raise ValueError("invalid screened evidence")
            body = binary_subject(row[0], text) if category(row[0]) else text
            check = self.chains.check(stem, body, opt, record["hits"])
            if check["state"] != "CONFLICT":
                if not shared:
                    check["proofs"].extend(self.scope.search(body))
                update(check)
            check["evidence"] = describe(self.engine, check["source"])
            check["claim"] = digest([row[0], label, text])
            check["rejected"] = opt["blocked"].get(opt["original"], [])
            check["reassigned"] = opt["original"] != opt["candidate"]
            checks.append(check)
        limits = constrain(layout, checks, relative)
        return dict(
            kind=layout.kind,
            shared=bool(shared),
            relative=relative,
            checks=checks,
            limits=limits,
            choice=limits["rule_choice"],
        )
