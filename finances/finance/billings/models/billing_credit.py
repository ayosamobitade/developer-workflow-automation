from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingCredit(BillingTenantModel):
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="credits")
    reference=models.CharField(max_length=100)
    status=models.CharField(max_length=12,choices=[("available","Available"),("exhausted","Exhausted"),("expired","Expired"),("void","Void")],default="available")
    currency=models.CharField(max_length=3,default="NGN")
    original_amount=models.DecimalField(max_digits=20,decimal_places=4)
    remaining_amount=models.DecimalField(max_digits=20,decimal_places=4)
    source=models.CharField(max_length=80,blank=True)
    source_reference=models.CharField(max_length=120,blank=True)
    description=models.TextField(blank=True)
    issued_at=models.DateTimeField()
    expires_at=models.DateTimeField(null=True,blank=True)
    class Meta:
     db_table="finance_billing_credits"
     constraints=[models.UniqueConstraint(fields=("organization","reference"),name="uq_bill_credit_ref"),models.CheckConstraint(condition=Q(original_amount__gt=0)&Q(remaining_amount__gte=0)&Q(remaining_amount__lte=F("original_amount")),name="ck_bill_credit_balance")]
     indexes=[models.Index(fields=("account","status","expires_at"),name="ix_bill_credit_status")]
