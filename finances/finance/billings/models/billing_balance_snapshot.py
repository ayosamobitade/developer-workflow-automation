from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingBalanceSnapshot(BillingTenantModel):
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="balance_snapshots")
    as_of=models.DateTimeField()
    currency=models.CharField(max_length=3,default="NGN")
    outstanding_amount=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    available_credit=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    overdue_amount=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    record_count=models.PositiveIntegerField(default=0)
    calculation_version=models.CharField(max_length=40,default="1")
    source_watermark=models.CharField(max_length=160,blank=True)
    class Meta:
     db_table="finance_billing_balance_snapshots"
     constraints=[models.UniqueConstraint(fields=("account","as_of","currency"),name="uq_bill_balance_point")]
     indexes=[models.Index(fields=("organization","as_of"),name="ix_bill_balance_date")]
