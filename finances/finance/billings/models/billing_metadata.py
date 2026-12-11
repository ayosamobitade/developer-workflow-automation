from django.db import models
from .base import BillingTenantModel

class BillingMetadata(BillingTenantModel):
    """Namespaced structured metadata attached to a billing resource."""
    resource_type=models.CharField(max_length=80)
    resource_id=models.CharField(max_length=100)
    namespace=models.CharField(max_length=80,default="custom")
    key=models.CharField(max_length=100)
    value=models.JSONField()
    is_sensitive=models.BooleanField(default=False)
    class Meta:
        db_table="finance_billing_metadata"
        constraints=[models.UniqueConstraint(fields=("organization","resource_type","resource_id","namespace","key"),name="uq_bill_metadata_key")]
        indexes=[models.Index(fields=("organization","resource_type","resource_id"),name="ix_bill_metadata_resource")]
