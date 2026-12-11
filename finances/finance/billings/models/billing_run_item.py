from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingRunItem(BillingTenantModel):
    """Account-level work item and outcome within a billing run."""
    run=models.ForeignKey("billings.BillingRun",on_delete=models.CASCADE,related_name="items")
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="billing_run_items")
    record=models.ForeignKey("billings.BillingRecord",null=True,blank=True,on_delete=models.PROTECT,related_name="run_items")
    item_key=models.CharField(max_length=140)
    status=models.CharField(max_length=12,choices=[("pending","Pending"),("processing","Processing"),("succeeded","Succeeded"),("skipped","Skipped"),("failed","Failed")],default="pending")
    amount=models.DecimalField(max_digits=20,decimal_places=4,null=True,blank=True)
    currency=models.CharField(max_length=3,default="NGN")
    input_data=models.JSONField(default=dict,blank=True)
    result_data=models.JSONField(default=dict,blank=True)
    error_code=models.CharField(max_length=80,blank=True)
    error_message=models.TextField(blank=True)
    processed_at=models.DateTimeField(null=True,blank=True)
    class Meta:
        db_table="finance_billing_run_items"
        constraints=[models.UniqueConstraint(fields=("run","item_key"),name="uq_bill_run_item_key"),models.CheckConstraint(condition=Q(amount__isnull=True)|Q(amount__gte=0),name="ck_bill_run_item_amt")]
        indexes=[models.Index(fields=("run","status"),name="ix_bill_run_item_status")]
