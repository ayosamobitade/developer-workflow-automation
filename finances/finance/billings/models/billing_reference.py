from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingReference(BillingTenantModel):
    """External/provider/legacy reference mapped to an internal billing resource."""
    resource_type=models.CharField(max_length=80)
    resource_id=models.CharField(max_length=100)
    provider=models.CharField(max_length=80,blank=True)
    reference_type=models.CharField(max_length=60)
    reference_value=models.CharField(max_length=180)
    is_primary=models.BooleanField(default=False)
    metadata=models.JSONField(default=dict,blank=True)
    class Meta:
        db_table="finance_billing_references"
        constraints=[models.UniqueConstraint(fields=("organization","provider","reference_type","reference_value"),name="uq_bill_ref_external"),models.UniqueConstraint(fields=("organization","resource_type","resource_id","reference_type"),condition=Q(is_primary=True),name="uq_bill_ref_primary")]
        indexes=[models.Index(fields=("organization","resource_type","resource_id"),name="ix_bill_reference_resource")]
