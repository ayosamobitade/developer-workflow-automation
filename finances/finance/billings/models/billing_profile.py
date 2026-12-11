from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingProfile(BillingTenantModel):
    """Legal, tax, contact and address identity used on bills and statements."""
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.CASCADE,related_name="profiles")
    name=models.CharField(max_length=120,default="Default")
    legal_name=models.CharField(max_length=180,blank=True)
    email=models.EmailField(blank=True)
    phone=models.CharField(max_length=40,blank=True)
    tax_identifier=models.CharField(max_length=100,blank=True)
    country_code=models.CharField(max_length=2,blank=True)
    state=models.CharField(max_length=100,blank=True)
    city=models.CharField(max_length=100,blank=True)
    address_line_1=models.CharField(max_length=255,blank=True)
    address_line_2=models.CharField(max_length=255,blank=True)
    postal_code=models.CharField(max_length=24,blank=True)
    is_default=models.BooleanField(default=False)
    is_active=models.BooleanField(default=True)
    class Meta:
        db_table="finance_billing_profiles"
        constraints=[models.UniqueConstraint(fields=("account","name"),name="uq_bill_profile_name"),models.UniqueConstraint(fields=("account",),condition=Q(is_default=True),name="uq_bill_profile_default")]
        indexes=[models.Index(fields=("organization","is_active"),name="ix_bill_profile_active")]
