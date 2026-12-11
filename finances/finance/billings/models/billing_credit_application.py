from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingCreditApplication(BillingTenantModel):
    credit=models.ForeignKey("billings.BillingCredit",on_delete=models.PROTECT,related_name="applications")
    record=models.ForeignKey("billings.BillingRecord",on_delete=models.PROTECT,related_name="credit_applications")
    amount=models.DecimalField(max_digits=20,decimal_places=4)
    applied_at=models.DateTimeField()
    reference=models.CharField(max_length=100,blank=True)
    reversed_at=models.DateTimeField(null=True,blank=True)
    reversal_reason=models.TextField(blank=True)
    class Meta:
     db_table="finance_billing_credit_applications"
     constraints=[models.CheckConstraint(condition=Q(amount__gt=0),name="ck_bill_credit_app_pos"),models.UniqueConstraint(fields=("organization","reference"),condition=~Q(reference=""),name="uq_bill_credit_app_ref")]
     indexes=[models.Index(fields=("credit","applied_at"),name="ix_bill_credit_app_date")]
