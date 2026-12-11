from django.db import models
from django.db.models import F,Q
from .base import BillingTenantModel

class BillingPeriod(BillingTenantModel):
    """Billing/accounting interval for recurring charges and statements."""
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.CASCADE,related_name="periods")
    name=models.CharField(max_length=120)
    code=models.CharField(max_length=64)
    starts_at=models.DateTimeField()
    ends_at=models.DateTimeField()
    status=models.CharField(max_length=12,choices=[("planned","Planned"),("open","Open"),("closed","Closed"),("void","Void")],default="planned")
    closed_at=models.DateTimeField(null=True,blank=True)
    class Meta:
        db_table="finance_billing_periods"
        constraints=[models.UniqueConstraint(fields=("account","code"),name="uq_bill_period_code"),models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")),name="ck_bill_period_range")]
        indexes=[models.Index(fields=("organization","status","starts_at"),name="ix_bill_period_status")]
