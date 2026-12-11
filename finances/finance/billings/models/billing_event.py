from django.db import models
from .base import BillingTenantModel

class BillingEvent(BillingTenantModel):
    """Transactional-outbox event for reliable billing lifecycle integrations."""
    event_type=models.CharField(max_length=120)
    aggregate_type=models.CharField(max_length=80)
    aggregate_id=models.CharField(max_length=100)
    event_version=models.PositiveSmallIntegerField(default=1)
    payload=models.JSONField(default=dict)
    delivery_status=models.CharField(max_length=12,choices=[("pending","Pending"),("processing","Processing"),("delivered","Delivered"),("failed","Failed"),("suppressed","Suppressed")],default="pending")
    occurred_at=models.DateTimeField()
    available_at=models.DateTimeField(null=True,blank=True)
    delivered_at=models.DateTimeField(null=True,blank=True)
    attempts=models.PositiveSmallIntegerField(default=0)
    last_error=models.TextField(blank=True)
    class Meta:
        db_table="finance_billing_events"
        indexes=[models.Index(fields=("organization","delivery_status","available_at"),name="ix_bill_event_delivery"),models.Index(fields=("aggregate_type","aggregate_id","occurred_at"),name="ix_bill_event_aggregate")]
