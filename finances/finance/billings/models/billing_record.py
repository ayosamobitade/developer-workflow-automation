from django.db import models
from django.db.models import F,Q
from .base import BillingTenantModel

class BillingRecord(BillingTenantModel):
    """Bill issued by this organization to a customer or another organization."""
    account=models.ForeignKey("billings.BillingAccount",on_delete=models.PROTECT,related_name="records")
    period=models.ForeignKey("billings.BillingPeriod",null=True,blank=True,on_delete=models.SET_NULL,related_name="records")
    number=models.CharField(max_length=64)
    direction=models.CharField(max_length=12,choices=[("receivable","Receivable"),("payable","Payable")],default="receivable")
    status=models.CharField(max_length=20,choices=[("draft","Draft"),("pending","Pending"),("partially_paid","Partially paid"),("paid","Paid"),("overdue","Overdue"),("void","Void"),("uncollectible","Uncollectible")],default="draft")
    billed_to_organization=models.ForeignKey("core_organizations.Organization",null=True,blank=True,on_delete=models.PROTECT,related_name="bills_received")
    customer_reference=models.CharField(max_length=120,blank=True)
    customer_name=models.CharField(max_length=180)
    customer_email=models.EmailField(blank=True)
    customer_address=models.JSONField(default=dict,blank=True)
    currency=models.CharField(max_length=3,default="NGN")
    subtotal=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    discount_total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    tax_total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    total=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    amount_paid=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    amount_due=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    issued_at=models.DateTimeField(null=True,blank=True)
    due_at=models.DateTimeField(null=True,blank=True)
    paid_at=models.DateTimeField(null=True,blank=True)
    description=models.TextField(blank=True)
    external_reference=models.CharField(max_length=120,blank=True)
    class Meta:
        db_table="finance_billing_records"
        ordering=("-created_at",)
        constraints=[models.UniqueConstraint(fields=("organization","number"),name="uq_bill_record_number"),models.CheckConstraint(condition=Q(subtotal__gte=0)&Q(discount_total__gte=0)&Q(tax_total__gte=0)&Q(total__gte=0)&Q(amount_paid__gte=0)&Q(amount_due__gte=0),name="ck_bill_record_nonneg"),models.CheckConstraint(condition=Q(amount_paid__lte=F("total")),name="ck_bill_record_paid_total")]
        indexes=[models.Index(fields=("organization","status","due_at"),name="ix_bill_record_due"),models.Index(fields=("account","created_at"),name="ix_bill_record_account_date"),models.Index(fields=("billed_to_organization","status"),name="ix_bill_record_billed_org")]
