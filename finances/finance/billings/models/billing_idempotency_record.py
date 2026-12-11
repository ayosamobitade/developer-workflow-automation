from django.db import models
from django.db.models import F,Q
from .base import BillingTenantModel

class BillingIdempotencyRecord(BillingTenantModel):
    """Tenant-scoped deduplication record for retry-safe billing operations."""
    key=models.CharField(max_length=180)
    operation=models.CharField(max_length=100)
    request_hash=models.CharField(max_length=64)
    status_code=models.PositiveSmallIntegerField(null=True,blank=True)
    response_body=models.JSONField(null=True,blank=True)
    resource_type=models.CharField(max_length=80,blank=True)
    resource_id=models.CharField(max_length=100,blank=True)
    locked_until=models.DateTimeField(null=True,blank=True)
    expires_at=models.DateTimeField(null=True,blank=True)
    completed_at=models.DateTimeField(null=True,blank=True)
    class Meta:
        db_table="finance_billing_idempotency"
        constraints=[models.UniqueConstraint(fields=("organization","key"),name="uq_bill_idempotency_key"),models.CheckConstraint(condition=Q(expires_at__isnull=True)|Q(locked_until__isnull=True)|Q(expires_at__gt=F("locked_until")),name="ck_bill_idempotency_exp")]
        indexes=[models.Index(fields=("organization","expires_at"),name="ix_bill_idempotency_exp")]
