from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingAccount(BillingTenantModel):
    code=models.CharField(max_length=64)
    name=models.CharField(max_length=180)
    account_type=models.CharField(max_length=20,choices=[("organization","Organization"),("customer","Customer"),("internal","Internal")],default="customer")
    status=models.CharField(max_length=16,choices=[("active","Active"),("suspended","Suspended"),("closed","Closed")],default="active")
    billed_to_organization=models.ForeignKey("core_organizations.Organization",null=True,blank=True,on_delete=models.PROTECT,related_name="received_billing_accounts")
    customer_reference=models.CharField(max_length=120,blank=True)
    customer_name=models.CharField(max_length=180,blank=True)
    customer_email=models.EmailField(blank=True)
    customer_phone=models.CharField(max_length=40,blank=True)
    default_currency=models.CharField(max_length=3,default="NGN")
    credit_limit=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    payment_terms_days=models.PositiveSmallIntegerField(default=0)
    notes=models.TextField(blank=True)
    metadata=models.JSONField(default=dict,blank=True)
    class Meta:
     db_table="finance_billing_accounts"
     constraints=[models.UniqueConstraint(fields=("organization","code"),name="uq_bill_account_code"),models.CheckConstraint(condition=Q(credit_limit__gte=0),name="ck_bill_acct_credit")]
     indexes=[models.Index(fields=("organization","status"),name="ix_bill_account_status"),models.Index(fields=("organization","customer_email"),name="ix_bill_account_email")]
