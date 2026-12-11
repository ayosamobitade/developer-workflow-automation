from django.db import models
from django.db.models import F,Q
from .base import BillingTenantModel

class BillingStatement(BillingTenantModel):
    """Point-in-time statement of account activity and balances."""
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="statements")
    period=models.ForeignKey("billings.BillingPeriod",null=True,blank=True,on_delete=models.SET_NULL,related_name="statements")
    number=models.CharField(max_length=64)
    status=models.CharField(max_length=12,choices=[("draft","Draft"),("issued","Issued"),("superseded","Superseded"),("void","Void")],default="draft")
    currency=models.CharField(max_length=3,default="NGN")
    opening_balance=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    charges_total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    credits_total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    payments_total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    closing_balance=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    range_start=models.DateTimeField()
    range_end=models.DateTimeField()
    issued_at=models.DateTimeField(null=True,blank=True)
    document=models.FileField(upload_to="finance/billing/statements/%Y/%m/",blank=True)
    class Meta:
        db_table="finance_billing_statements"
        constraints=[models.UniqueConstraint(fields=("organization","number"),name="uq_bill_statement_no"),models.CheckConstraint(condition=Q(range_end__gt=F("range_start")),name="ck_bill_statement_range")]
        indexes=[models.Index(fields=("account","range_start","range_end"),name="ix_bill_stmt_acct_range")]
