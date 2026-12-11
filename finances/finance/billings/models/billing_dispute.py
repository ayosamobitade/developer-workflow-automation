from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingDispute(BillingTenantModel):
    """Customer dispute raised against a billing record."""
    record=models.ForeignKey("billings.BillingRecord",on_delete=models.PROTECT,related_name="disputes")
    reference=models.CharField(max_length=100)
    status=models.CharField(max_length=16,choices=[("open","Open"),("under_review","Under review"),("resolved","Resolved"),("rejected","Rejected"),("withdrawn","Withdrawn")],default="open")
    reason_code=models.CharField(max_length=80,blank=True)
    description=models.TextField()
    disputed_amount=models.DecimalField(max_digits=20,decimal_places=4)
    currency=models.CharField(max_length=3,default="NGN")
    raised_by_name=models.CharField(max_length=180,blank=True)
    raised_by_email=models.EmailField(blank=True)
    opened_at=models.DateTimeField()
    resolved_at=models.DateTimeField(null=True,blank=True)
    class Meta:
        db_table="finance_billing_disputes"
        constraints=[models.UniqueConstraint(fields=("organization","reference"),name="uq_bill_dispute_ref"),models.CheckConstraint(condition=Q(disputed_amount__gt=0),name="ck_bill_dispute_pos")]
        indexes=[models.Index(fields=("organization","status","opened_at"),name="ix_bill_dispute_status")]
