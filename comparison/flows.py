from decimal import Decimal

from django.db import models
from viewflow import this
from viewflow.workflow import flow


class Record(models.Model):
    facts = models.JSONField()
    route = models.CharField(max_length=50)


def severe(f):
    if "high" in f:
        return f["high"] or (f["supplier"] == "new" and f["bids"] < 2)
    return f["urgent"] or (f["asset"] == "press" and f["repairs"] >= 2)


def escalation(f):

    if "high" in f:
        return Decimal(f["amount"]) >= 2000 or f["due"] < "2026-01-01"
    return Decimal(f["cost"]) >= 750 or f["inspection"] < "2026-01-01"


class Routing(flow.Flow):
    start = flow.StartHandle().Next(this.route)
    route = (
        flow.Switch()
        .Case(this.severe, lambda a: severe(a.process.data))
        .Case(this.escalated, lambda a: escalation(a.process.data))
        .Default(this.standard)
    )
    severe = flow.End()
    escalated = flow.End()
    standard = flow.End()
