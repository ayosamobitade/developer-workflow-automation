from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingAdjustment(BillingTenantModel):
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="adjustments")
    record=models.ForeignKey("billings.BillingRecord",null=True,blank=True,on_delete=models.PROTECT,related_name="adjustments")
    reference=models.CharField(max_length=80)
    adjustment_type=models.CharField(max_length=16,choices=[("credit","Credit"),("debit","Debit"),("write_off","Write-off"),("correction","Correction")])
    status=models.CharField(max_length=12,choices=[("draft","Draft"),("approved","Approved"),("applied","Applied"),("void","Void")],default="draft")
    currency=models.CharField(max_length=3,default="NGN")
    amount=models.DecimalField(max_digits=20,decimal_places=4)
    reason=models.TextField()
    approved_at=models.DateTimeField(null=True,blank=True)
    applied_at=models.DateTimeField(null=True,blank=True)
    class Meta:
     db_table="finance_billing_adjustments"
     constraints=[models.UniqueConstraint(fields=("organization","reference"),name="uq_bill_adjust_ref"),models.CheckConstraint(condition=Q(amount__gt=0),name="ck_bill_adjust_pos")]
     indexes=[models.Index(fields=("organization","status","created_at"),name="ix_bill_adjust_status")]
