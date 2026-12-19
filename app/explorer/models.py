"""What a person decided. Nothing here is a pipeline result."""
from django.db import models


class CaseAction(models.Model):
    """A decision on one case. The newest one that is not undone counts."""

    CONFIRM, REJECT = "confirm", "reject"
    KINDS = [(CONFIRM, "Confirmed"), (REJECT, "Rejected")]

    dataset = models.CharField(max_length=200)
    case_id = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=KINDS)
    name = models.CharField(max_length=120, blank=True)
    reason = models.CharField(max_length=500)
    # Case ids can change when clustering is rerun; the units say what was judged.
    unit_ids = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    undone_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["dataset", "case_id"])]

    @classmethod
    def current(cls, dataset: str) -> dict[str, "CaseAction"]:
        """The decision that counts for each case."""
        found: dict[str, CaseAction] = {}
        for action in cls.objects.filter(dataset=dataset, undone_at=None):
            found.setdefault(action.case_id, action)
        return found
