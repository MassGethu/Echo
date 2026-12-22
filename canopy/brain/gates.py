"""Pure decision gates shared by threshold fitting and unit scoring."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    """Fitted thresholds for one embedding space."""

    quality_min: float
    noise_hi: float
    noise_lo: float
    p_min: float
    margin_min: float
    d_known: float
    d_unknown: float


@dataclass(frozen=True)
class Evidence:
    """Model evidence for a single unit, with missing signals kept as null."""

    quality: float | None
    noise_prob: float | None = None
    top_prob: float | None = None
    margin: float | None = None
    knn_dist: float | None = None
    detection: str | None = None


@dataclass
class Verdict:
    """The selected category, its reason, and the gates that ran."""

    category: str
    reason: str
    trace: list[dict]


def classify(evidence: Evidence, thresholds: Thresholds) -> Verdict:
    """Apply the sequential gates to one unit using supplied thresholds."""
    trace: list[dict] = []

    def record(gate: str, value, threshold, passed: bool | None) -> bool | None:
        passed = None if passed is None else bool(passed)
        trace.append({"gate": gate, "value": value, "threshold": threshold, "passed": passed})
        return passed

    if evidence.detection is not None:
        if not record("animal_detection", evidence.detection, "animal", evidence.detection == "animal"):
            return Verdict("NOISE", "No animal was detected in this unit.", trace)

    quality = evidence.quality
    if not record("quality", quality, thresholds.quality_min,
                  quality is not None and quality >= thresholds.quality_min):
        return Verdict("AMBIGUOUS", "Quality evidence is missing or too weak.", trace)

    noise = evidence.noise_prob
    if evidence.detection is None:
        if noise is None:
            record("noise_high", None, thresholds.noise_hi, None)
            record("biological_evidence", None, thresholds.noise_lo, None)
        elif record("noise_high", noise, thresholds.noise_hi, noise >= thresholds.noise_hi):
            return Verdict("NOISE", "The noise score met the noise threshold.", trace)
        elif not record("biological_evidence", noise, thresholds.noise_lo, noise <= thresholds.noise_lo):
            return Verdict("AMBIGUOUS", "Biological evidence is uncertain.", trace)

    prob, margin, distance = evidence.top_prob, evidence.margin, evidence.knn_dist
    known_prob = record("known_probability", prob, thresholds.p_min, prob is not None and prob >= thresholds.p_min)
    known_margin = record("known_margin", margin, thresholds.margin_min,
                          margin is not None and margin >= thresholds.margin_min)
    known_distance = record("known_distance", distance, thresholds.d_known,
                            distance is not None and distance <= thresholds.d_known)
    if known_prob and known_margin and known_distance:
        return Verdict("KNOWN", "Probability, margin, and distance support a known match.", trace)
    unfamiliar_prob = record("unfamiliar_probability", prob, thresholds.p_min,
                             None if prob is None else prob < thresholds.p_min)
    unfamiliar_distance = record("unfamiliar_distance", distance, thresholds.d_unknown,
                                 None if distance is None else distance >= thresholds.d_unknown)
    if unfamiliar_prob and unfamiliar_distance:
        return Verdict("UNFAMILIAR", "Classifier probability is low and the unit is distant from known references.", trace)
    if unfamiliar_prob:
        return Verdict("UNFAMILIAR", "Classifier probability is below the known-match threshold.", trace)
    if unfamiliar_distance:
        return Verdict("UNFAMILIAR", "The unit is distant from known references.", trace)
    return Verdict("AMBIGUOUS", "The evidence is insufficient for a known or unfamiliar match.", trace)
