"""287. Remove proof producers before conflict resolution and duplicate folding.

Categories describe the proof operator, not whether its developer saw the exam.
Keep the retrieval pool, dates, objections and review flags fixed in all arms.
"""

from .cases286_engine import Cases
from .integrated274_proof import validate

# Document comparison operators work on retrieved text. A reviewed passage can
# still depend on a hand-selected corpus even when the comparison is generic.
TEXT = frozenset("""
same_text whole_relation whole_predicate whole_provision whole_paragraph
located_equivalent located_whole_predicate meaning190 verified_rule186
statutory_relation reviewed_passage all_atoms189
""".split())
APPLICATION = frozenset("""
charge_comparison incidental_sound recording_copy_requirement review_appeal
review_retrial review_joinder effect_choice effect_record effect_standing
effect_dismissal effect_retainer effect_jury statement_content utterance_as_act
purpose_consensus
""".split())
REGISTERED = frozenset("""
amendment_on_remand appeal_scope corroborated_order counsel counterexample_to_exclusion
custody_register deadline default_counterexample definition disclosure_appeal
echo filing indivisible ineffective_waiver intervening_judgment nonapplication
object_of_proof ordered_examination other_trial_transcript parallel_limits
partial_amendment proof_standard quoted_definition quoted_item_scope
quoted_statutory_definition related_holdings remedy required_element resubmission
same_right sentencing_opportunity service_necessity single_ground statutory_consequences
stay_defect tender
""".split())
SPECIALIZED = frozenset("""
aggravation aligned_scope appeal_window application_order_effect arrest_class
assignment_contrast bail_competence calendar_exceptions claimant_list_transfer
closed_immediate_effect closed_mode conditional_discretion corporate_party
decision_then_remedy delegated_procedure distinct_personal_knowledge earlier_collection
enumerated_decision exclusive_objection_ground express_nonapplication graph_basis
graph_primary graph_witness immediate_effect joined_fine_transition later_cutoff
later_instance_cutoff linked_period list_override listed_document listed_duty
mandatory_counsel participation_limit particulars prior_paragraph_list
prisoner_retrial required_written_form revocation_by_agreement separate_witness
suspension trial_jurisdiction stage_scope continued_evidence victim_capacity
jury_process appeal_form declaration_deadline
""".split())
FAMILIES = ("statute", "precedent", "application", "registered", "specialized")
ARMS = {k: frozenset([k]) for k in FAMILIES}
ARMS["text_only"] = frozenset(FAMILIES[2:])


def family(p):
    m = p["method"]
    if m in TEXT:
        return "precedent" if any(k.startswith("p") for k in p["ids"]) else "statute"
    if m in APPLICATION:
        return "application"
    if m in REGISTERED or m.startswith(("reviewed_", "opinion_")):
        return "registered"
    if m in SPECIALIZED or m.startswith("semantic_"):
        return "specialized"
    raise ValueError("unclassified proof operator " + m)


class Ablation(Cases):
    def __init__(self, book, excluded=()):
        super().__init__(book)
        self.excluded = frozenset(excluded)
        if self.excluded.difference(FAMILIES):
            raise ValueError("unknown family")

    def keep(self, q, paths):
        retained = []
        for p in paths:
            validate(q, p)
            if p.get("request", q.key) != q.key:
                raise ValueError("unbound evidence")
            if family(p) not in self.excluded:
                retained.append(p)
        return retained

    def mask(self, q, packet):
        return dict(
            packet, paths={k: self.keep(q, v) for k, v in packet["paths"].items()}
        )

    def review(self, q):
        paths, report = super().review(q)
        return self.keep(q, paths), report

    def search(self, q):
        paths, report = super().search(q)
        return self.keep(q, paths), report

    def decide(self, q, core, extra):
        return super().decide(q, self.mask(q, core), self.mask(q, extra))
