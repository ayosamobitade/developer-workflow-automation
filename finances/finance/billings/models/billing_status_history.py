from django.conf import settings
from django.db import models
from .base import BillingTenantModel

class BillingStatusHistory(BillingTenantModel):
    """Append-only state transition history for billing resources."""
    resource_type=models.CharField(max_length=80)
    resource_id=models.CharField(max_length=100)
    from_status=models.CharField(max_length=40,blank=True)
    to_status=models.CharField(max_length=40)
    reason=models.TextField(blank=True)
    changed_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="billing_status_changes")
    changed_at=models.DateTimeField()
    transition_data=models.JSONField(default=dict,blank=True)
    class Meta:
        db_table="finance_billing_status_history"
        ordering=("-changed_at",)
        indexes=[models.Index(fields=("organization","resource_type","resource_id","changed_at"),name="ix_bill_status_resource"),models.Index(fields=("organization","to_status","changed_at"),name="ix_bill_status_date")]
