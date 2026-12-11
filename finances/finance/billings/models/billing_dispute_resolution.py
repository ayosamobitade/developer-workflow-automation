from django.conf import settings
from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingDisputeResolution(BillingTenantModel):
    """Decision, evidence and financial outcome for a billing dispute."""
    dispute=models.OneToOneField("billings.BillingDispute",on_delete=models.PROTECT,related_name="resolution")
    outcome=models.CharField(max_length=24,choices=[("upheld","Upheld"),("partially_upheld","Partially upheld"),("reversed","Reversed"),("compromised","Compromised"),("dismissed","Dismissed")])
    decision=models.TextField()
    adjustment=models.ForeignKey("billings.BillingAdjustment",null=True,blank=True,on_delete=models.PROTECT,related_name="dispute_resolutions")
    amount_awarded=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    decided_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="billing_dispute_decisions")
    decided_at=models.DateTimeField()
    evidence=models.JSONField(default=list,blank=True)
    class Meta:
        db_table="finance_billing_dispute_resolutions"
        constraints=[models.CheckConstraint(condition=Q(amount_awarded__gte=0),name="ck_bill_dispute_award")]
