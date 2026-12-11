from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingAdjustmentLine(BillingTenantModel):
    adjustment=models.ForeignKey("billings.BillingAdjustment",on_delete=models.CASCADE,related_name="lines")
    source_line=models.ForeignKey("billings.BillingLine",null=True,blank=True,on_delete=models.SET_NULL,related_name="adjustment_lines")
    description=models.CharField(max_length=255)
    amount=models.DecimalField(max_digits=20,decimal_places=4)
    tax_amount=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    position=models.PositiveIntegerField(default=0)
    class Meta:
     db_table="finance_billing_adjustment_lines"
     constraints=[models.UniqueConstraint(fields=("adjustment","position"),name="uq_bill_adj_line_pos"),models.CheckConstraint(condition=Q(amount__gt=0)&Q(tax_amount__gte=0),name="ck_bill_adj_line_amt")]
