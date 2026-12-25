"""Review one item, one accused and one proposed use. No option text enters this path."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from . import agreement, confession, custody, exclusion, hearsay, search_seizure
from . import investigation as inquiry
from . import prosecution as charging
from . import judgment as decisions
from . import trial as hearings
from . import appeal as appeals
from . import special as exceptional
from . import court as courts
from . import procedure as procedural
from . import principles as foundations
from .evidence_review import EDITION, EvidenceScreen
from .legal_schema import SCHEMA_VERSION, LegalReasoningSchema, NodeType

SCHEMA = "law_rag.evidence_review.v1"


def _unique(values):
    return list(dict.fromkeys(values))


@dataclass(frozen=True)
class Review:
    as_of: str | None
    screens: dict[str, EvidenceScreen]
    holds: tuple[str, ...]
    links: tuple[str, ...]

    def to_dict(self):
        stages = {key: screen.to_dict() for key, screen in self.screens.items()}
        dated = any(h.endswith(".date_review") for h in self.holds)
        refs = {}
        for key, screen in self.screens.items():
            for ref in screen.references:
                refs.setdefault(ref, []).append(key)
        # A candidate in a later module is only a local, conditional result.
        for stage in stages.values():
            stage["conditional"] = bool(self.holds)
        order = list(stages)
        if "confession" in stages and stages["confession"]["classification"] == "own":
            order.insert(
                next((i for i, k in enumerate(order) if k in foundations.LATE), len(order)),
                "corroboration",
            )
            stages["corroboration"] = dict(
                route=stages["confession"]["corroboration_route"],
                source="confession",
                follow_up=[],
                conditional=bool(self.holds),
                review_required=True,
                admissibility=None,
            )
        return dict(
            schema=SCHEMA,
            as_of=self.as_of,
            edition=None if dated else EDITION,
            route="date_review" if dated else "pending_review" if self.holds else "review_required",
            review_required=True,
            admissibility=None,
            order=order,
            stages=stages,
            holds=list(self.holds),
            links=list(self.links),
            reference_modules=refs,
            follow_up=_unique(q for s in stages.values() for q in s["follow_up"]),
        )

    def graph(self):
        """Keep stage-specific facts distinct and share only identical legal authority IDs."""
        nodes, edges = {}, []
        for key, screen in self.screens.items():
            part = screen.graph()
            ids = {}
            for n in part.nodes:
                authority = n.node_type == NodeType.LEGAL_BASIS
                uid = n.node_id if authority else f"{key}.{n.node_id}"
                ids[n.node_id] = uid
                if uid in nodes:
                    old = nodes[uid]
                    nodes[uid] = replace(old, provenance=tuple(_unique(old.provenance + n.provenance)))
                else:
                    nodes[uid] = replace(n, node_id=uid)
            edges.extend(
                replace(
                    e,
                    relation_id=f"{key}.{e.relation_id}",
                    source_id=ids[e.source_id],
                    target_id=ids[e.target_id],
                )
                for e in part.relations
            )
        graph = LegalReasoningSchema(
            SCHEMA_VERSION,
            "kr.criminal.integrated_evidence",
            "criminal_procedure",
            "형사소송법 통합 증거 검토",
            tuple(nodes.values()),
            tuple(edges),
            self.to_dict(),
        )
        graph.validate()
        return graph


def _parse(cls, raw, when):
    if raw is None:
        return None
    if not isinstance(raw, dict) or "as_of" in raw:
        raise ValueError("provide one object per stage and a single top-level as_of")
    return cls(as_of=when, **raw)


def _procedures(inv, as_of, arrest, detention, interview, search, stmt, report, usage):
    # Resolve the status before custody validates facts that apply only to a suspect.
    if inv and inv.questioning and inv.questioning.suspect:
        if interview is None:
            interview = {"suspect": True}
        elif isinstance(interview, dict) and interview.get("suspect") is None:
            interview = dict(interview, suspect=True)
    if inv and inv.opening and inv.opening.trigger == "emergency_arrest":
        if arrest is None:
            arrest = {"basis": "emergency"}
        elif isinstance(arrest, dict) and arrest.get("basis", "unknown") == "unknown":
            arrest = dict(arrest, basis="emergency")
    ar = custody.Arrest(**arrest) if arrest is not None else None
    det = custody.Detention(**detention) if detention is not None else None
    iv = custody.Interview(**interview) if interview is not None else None
    seizure = _parse(search_seizure.Seizure, search, as_of)
    links = []
    if inv:
        if inv.opening:
            if inv.opening.started is False and (
                ar or det or iv or (inv.body and inv.body.basis in inquiry.SEARCH)
            ):
                raise ValueError("separate preliminary checks from later compulsory measures")
            if inv.opening.trigger == "emergency_arrest":
                if ar and ar.basis not in {"unknown", "emergency"}:
                    raise ValueError("conflicting arrest basis")
                links.append("investigation.opening -> arrest.emergency")
        if inv.body:
            if iv or stmt or report or (usage and usage.material != "object"):
                raise ValueError("separate the physical exhibit from any statement or report")
            expected = inquiry.SEARCH.get(inv.body.basis)
            if expected:
                if seizure is None:
                    seizure = search_seizure.Seizure(as_of=as_of, basis=expected)
                if seizure.basis != expected or seizure.digital is not None:
                    raise ValueError("inconsistent specimen seizure")
                links.append("investigation.body -> search." + expected)
            elif seizure:
                raise ValueError("separate this body procedure from the seizure")
        if inv.questioning:
            q = inv.questioning
            if (
                inv.opening
                and inv.opening.trigger in {"attendance", "suspect_record", "emergency_arrest"}
                and q.suspect is False
            ):
                raise ValueError("review the earlier witness phase separately")
            if seizure or (usage and usage.material == "object"):
                raise ValueError("questioning requires a separate statement review")
            if q.suspect is False and (iv or ar or det):
                raise ValueError("separate witness questioning from custody and suspect interviews")
            if q.suspect is True:
                if iv and iv.suspect is False:
                    raise ValueError("conflicting suspect status")
                links.append("investigation.questioning -> interview")
            elif q.suspect is None and iv and iv.suspect is not None:
                raise ValueError("resolve the status in investigation.questioning first")
        if inv.possible_arrest:
            if ar is None:
                ar = custody.Arrest()
            links.append("investigation.liberty -> arrest")
        if (
            inv.stop
            and inv.stop.belongings == "evidence"
            and not seizure
            and not (iv or inv.questioning or inv.body or ar or det or stmt or report)
        ):
            seizure = search_seizure.Seizure(as_of=as_of)
            links.append("investigation.stop -> search")

    return ar, det, iv, seizure, links


def assess(
    *,
    as_of=None,
    investigation=None,
    prosecution=None,
    judgment=None,
    trial=None,
    appeal=None,
    special=None,
    court=None,
    procedure=None,
    principles=None,
    arrest=None,
    detention=None,
    interview=None,
    search=None,
    collection=None,
    statement=None,
    reported=None,
    use=None,
):
    """Compose existing fact contracts without treating a pending check as permission."""
    if as_of is not None and (
        not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of
    ):
        raise ValueError("as_of must be YYYY-MM-DD")
    if all(
        v is None
        for v in (
            investigation,
            prosecution,
            judgment,
            trial,
            appeal,
            special,
            court,
            procedure,
            principles,
            arrest,
            detention,
            interview,
            search,
            collection,
            statement,
            reported,
            use,
        )
    ):
        raise ValueError("at least one review stage is required")
    inv = inquiry.Investigation(**investigation) if investigation is not None else None
    event = _parse(exclusion.Collection, collection, as_of)
    stmt = _parse(confession.Statement, statement, as_of)
    report = _parse(hearsay.StatementUse, reported, as_of)
    usage = _parse(agreement.Use, use, as_of)
    steps, procedure_links = {}, []
    if procedure is not None:
        steps, appeal, special = procedural.review(
            procedure, as_of, prosecution or {}, trial or {}, appeal, special, procedure_links
        )
        detention = procedural.link_detention(steps, detention, procedure_links)
    ar, det, iv, seizure, links = _procedures(
        inv, as_of, arrest, detention, interview, search, stmt, report, usage
    )
    if stmt and stmt.collection:
        if event or seizure:
            raise ValueError("a separate interrogation needs its own review")
        event = stmt.collection
        stmt = replace(stmt, collection=None)
        links.append("statement.collection -> exclusion")
    if seizure and event:
        raise ValueError("use search.collection for this seizure")
    if seizure and (arrest is not None or det or iv or (ar and ar.basis != "unknown")):
        if iv or not ar or seizure.basis not in search_seizure.ARREST:
            raise ValueError("only an arrest-related seizure belongs in this review")
        if seizure.basis == "emergency_arrest" and ar.basis != "emergency":
            raise ValueError("emergency_arrest requires an emergency arrest")
        links.append("arrest -> search")
    elif not seizure and (ar or det or iv or inv):
        if iv or (inv and inv.questioning):
            method = "questioning"
            source = "interview" if iv else "investigation.questioning"
        elif inv and inv.body:
            method, source = "investigation", "investigation.body"
        elif ar or det or (inv and inv.escort):
            method, source = "arrest", "custody" if ar or det else "investigation.escort"
        else:
            method, source = "investigation", "investigation"
        if event is None:
            event = exclusion.Collection(as_of=as_of, collector="investigator", method=method)
        elif event.collector != "investigator" or event.method != method:
            raise ValueError("incompatible collection for procedure")
        links.append(source + " -> exclusion")
    if report and report.consent and (report.purpose == "truth" or report.reused_for_truth):
        if usage is None:
            material = {
                "oral": "oral",
                "repeated_oral": "oral",
                "other": "unknown",
                "unknown": "unknown",
            }.get(report.form, "document")
            usage = agreement.Use(as_of=as_of, purpose="proof", material=material)
            links.append("hearsay.consent -> agreement")
    if usage and (stmt or report) and usage.material == "object":
        raise ValueError("a non-statement exhibit cannot represent this statement")
    if (
        stmt
        and report
        and report.form == "police_record"
        and stmt.kind == "own"
        and report.original == "other"
    ):
        raise ValueError("conflicting speaker for the same record")
    if report and usage:
        if report.form in {"oral", "repeated_oral"} and usage.material == "document":
            raise ValueError("oral testimony and a document require separate reviews")
        if (
            report.form
            in {
                "document",
                "police_record",
                "record_of_oral",
                "private_document",
                "document_314",
                "record_of_repeated_oral",
            }
            and usage.material == "oral"
        ):
            raise ValueError("a record is distinct from oral testimony")
    if stmt and usage:
        if (
            stmt.voluntary is not None
            and usage.voluntary is not None
            and stmt.voluntary != usage.voluntary
        ):
            raise ValueError("conflicting voluntariness for the same statement")
        if stmt.voluntary is not None and usage.voluntary is None:
            usage = replace(usage, voluntary=stmt.voluntary)
            links.append("confession.voluntary -> agreement.voluntary")
        elif usage.voluntary is not None and stmt.voluntary is None:
            stmt = replace(stmt, voluntary=usage.voluntary)
            links.append("agreement.voluntary -> confession.voluntary")

    screens = {}
    holds = []
    later = {}
    if prosecution is not None:
        later, prosecution_links = charging.review(prosecution, as_of, inv)
        links.extend(prosecution_links)
        if "complaint" in later:
            screens["complaint"] = later.pop("complaint")
    if inv:
        boundary = inquiry.assess(inv, as_of)
        screens["investigation"] = boundary
        if boundary.route != "criteria_review":
            holds.append("investigation." + boundary.route)
        # A defect in prosecution or registration alone need not conflict with
        # the reviewer's finding about evidence collection.
        collection_risks = set(boundary.risks) - {
            "inducement",
            "booked",
            "opening_mismatch",
            "documented",
            "recorded",
        }
        if collection_risks and (seizure.collection if seizure else event).violation is False:
            holds.append("investigation.conflict")
    for facts in (ar, det, iv):
        if facts is None:
            continue
        context = ar if facts is det else None
        if facts is det and inv and inv.possible_arrest and facts.elapsed_seconds is not None:
            # A later formal arrest time cannot settle the start of an earlier restraint.
            raise ValueError("resolve the initial restraint before assessing the detention clock")
        stage = custody.assess(facts, as_of, arrest=context)
        key = stage.classification
        screens[key] = stage
        if stage.route != "criteria_review":
            holds.append(key + "." + stage.route)
        if stage.risks and (
            (seizure and facts is ar and seizure.lawful_arrest is True)
            or (event and event.violation is False and (iv is None or facts is iv))
        ):
            holds.append(key + ".conflict")
    if seizure:
        result = search_seizure.assess(seizure)
        screens["search"] = result
        if result.route != "criteria_review":
            holds.append("search." + result.route)
        if result.exclusion_route and result.exclusion_route != "no_violation_reported":
            holds.append("exclusion." + result.exclusion_route)
        if result.derivative_route:
            holds.append("derivative." + result.derivative_route)
    elif event:
        result = exclusion.assess(event)
        screens["exclusion"] = result
        if result.route != "no_violation_reported":
            holds.append("exclusion." + result.route)
        if result.derivative_route:
            holds.append("derivative." + result.derivative_route)

    screens.update(later)
    if trial is not None:
        proceedings, stmt, report, usage = hearings.review(
            trial, as_of, prosecution or {}, stmt, report, usage, links
        )
        screens.update(proceedings)
    if court is not None:
        bench = courts.review(court, as_of, trial or {}, prosecution or {}, links)
        screens.update(bench)
        if judgment is None and any("ruling" in stage.findings for stage in bench.values()):
            judgment = {"ruling": {"grounds": []}}
    if judgment is not None:
        screens.update(decisions.review(judgment, as_of, screens, prosecution or {}, links))
    if steps:
        links.extend(procedure_links)
        if appeal and any(s.findings.get("remedy") for s in steps.values()):
            if "recusal" in screens or special or (
                "ruling" in screens and appeal.get("kind") == "immediate"
            ):
                raise ValueError("separate cost and other appeals")
        screens.update(steps)
    remedies = appeals.review(appeal, as_of, screens, links) if appeal is not None else {}
    immediate = False
    if special is not None:
        if appeal and "recusal" in screens and screens["recusal"].findings.get("remedy"):
            raise ValueError("separate recusal and special procedure remedies")
        stages, stmt = exceptional.review(
            special, as_of, judgment or {}, appeal, screens, stmt, links
        )
        screens.update(stages)
        immediate = exceptional.evidence_phase(stages) == "immediate"
        if immediate and report:
            links.append("immediate -> hearsay.scope")
    screens.update(remedies)
    pending = {}
    if principles is not None:
        for key, stage in foundations.review(principles, as_of, trial or {}, iv, links).items():
            if key in foundations.LATE and stage.route != "date_review":
                pending[key] = stage
            else:
                screens[key] = stage
        if "property" in screens and seizure:
            links.append("search -> property")
        if "surrender" in screens and stmt:
            links.append("surrender -> separate confession review")
    for name, step in screens.items():
        if isinstance(step, charging.Procedure) and step.route != "criteria_review":
            holds.append(name + "." + step.route)
    if (
        "charge" in screens
        and inv
        and screens["investigation"].findings.get("entrapment") == "prosecution_review"
    ):
        links.append("investigation.entrapment -> charge")
        holds.append("charge.inducement_review")

    # First check voluntariness. Only admit a support inventory to the final pass
    # when no upstream screen is open and the reviewer supplied the other prerequisites.
    if stmt:
        pre = confession.assess(replace(stmt, other_requirements_met=None, support=None))
        screens["confession"] = pre
        if pre.route != "other_requirements_review":
            holds.append("confession." + pre.route)
    if report:
        h = hearsay.assess(report, immediate=immediate)
        screens["hearsay"] = h
        if h.route not in {"candidate", "outside_rule", "consent_review"}:
            holds.append("hearsay." + h.route)
    if usage:
        a = agreement.assess(usage)
        screens["agreement"] = a
        if a.route not in {"consent_candidate", "refresh_candidate", "impeachment_candidate"}:
            holds.append("agreement." + a.route)
        if usage.purpose in {"impeachment", "refresh"} and (stmt or report):
            holds.append("agreement.limited_use")
        if report and report.consent is False and a.route == "consent_candidate":
            holds.append("agreement.consent_conflict")
        if report and screens["hearsay"].route == "consent_review" and a.route != "consent_candidate":
            holds.append("hearsay.consent_unresolved")
    # Never combine a usable screen from one edition window with a held screen.
    dates = tuple(f"{key}.date_review" for key, s in screens.items() if s.route == "date_review")
    if dates:
        return Review(as_of, {}, dates, ())
    if stmt and not holds:
        final = confession.assess(stmt)
        screens["confession"] = final
        if final.corroboration_route not in {"combined_weight_review", "not_own_confession"}:
            holds.append(
                "confession."
                + (
                    final.route
                    if final.corroboration_route == "deferred"
                    else final.corroboration_route
                )
            )
    elif stmt:
        if pre.route == "other_requirements_review":
            screens["confession"] = replace(
                pre, checks=tuple(c for c in pre.checks if c.key != "other_requirements")
            )
        if stmt.kind == "own":
            links.append("corroboration deferred")
    foundations.finish_proof(pending, screens, holds, links, usage, report)
    return Review(as_of, screens, tuple(holds), tuple(links))
