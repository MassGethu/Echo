"""Independent recurrence and source diversity for unfamiliar-pattern cases."""

from collections import Counter
from dataclasses import dataclass
from math import log
from typing import Iterable, Mapping


@dataclass(frozen=True)
class Recurrence:
    """Counts and normalised source entropy after collapsing repeated units."""

    observations: int
    sources: int
    unknown_sources: int
    source_entropy: float | None


def measure_recurrence(
    member_observations: Iterable[str], sources_by_observation: Mapping[str, str | None],
) -> Recurrence:
    """Count each recording or image once and keep missing sources separate."""
    observations = set(member_observations)
    sources = Counter(source for obs in sorted(observations) if (source := sources_by_observation.get(obs)))
    attributed = sum(sources.values())
    entropy = None
    if len(sources) == 1:
        entropy = 0.0
    elif len(sources) > 1:
        shares = [count / attributed for count in sources.values()]
        entropy = min(1.0, -sum(share * log(share) for share in shares) / log(len(sources)))
    return Recurrence(len(observations), len(sources), len(observations) - attributed, entropy)
