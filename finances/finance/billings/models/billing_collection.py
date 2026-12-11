from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingCollection(BillingTenantModel):
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="collections")
    record=models.ForeignKey("billings.BillingRecord",null=True,blank=True,on_delete=models.PROTECT,related_name="collections")
    reference=models.CharField(max_length=100)
    status=models.CharField(max_length=16,choices=[("scheduled","Scheduled"),("in_progress","In progress"),("succeeded","Succeeded"),("failed","Failed"),("cancelled","Cancelled")],default="scheduled")
    amount=models.DecimalField(max_digits=20,decimal_places=4)
    currency=models.CharField(max_length=3,default="NGN")
    scheduled_at=models.DateTimeField(null=True,blank=True)
    started_at=models.DateTimeField(null=True,blank=True)
    completed_at=models.DateTimeField(null=True,blank=True)
    next_attempt_at=models.DateTimeField(null=True,blank=True)
    attempt_count=models.PositiveIntegerField(default=0)
    failure_reason=models.TextField(blank=True)
    class Meta:
     db_table="finance_billing_collections"
     constraints=[models.UniqueConstraint(fields=("organization","reference"),name="uq_bill_collection_ref"),models.CheckConstraint(condition=Q(amount__gt=0),name="ck_bill_collect_pos")]
     indexes=[models.Index(fields=("organization","status","next_attempt_at"),name="ix_bill_collect_next")]
