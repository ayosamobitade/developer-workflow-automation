from django.db import models
from django.db.models import Q
from .base import BillingTenantModel

class BillingLine(BillingTenantModel):
    """Itemized charge line belonging to a billing record."""
    record=models.ForeignKey("billings.BillingRecord",on_delete=models.CASCADE,related_name="lines")
    position=models.PositiveIntegerField(default=0)
    code=models.CharField(max_length=80,blank=True)
    description=models.CharField(max_length=255)
    quantity=models.DecimalField(max_digits=18,decimal_places=4,default=1)
    unit_amount=models.DecimalField(max_digits=20,decimal_places=4)
    discount_amount=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    tax_amount=models.DecimalField(max_digits=20,decimal_places=4,default=0)
    line_total=models.DecimalField(max_digits=20,decimal_places=4)
    tax_code=models.CharField(max_length=64,blank=True)
    service_period_start=models.DateTimeField(null=True,blank=True)
    service_period_end=models.DateTimeField(null=True,blank=True)
    source_type=models.CharField(max_length=80,blank=True)
    source_id=models.CharField(max_length=100,blank=True)
    class Meta:
        db_table="finance_billing_lines"
        ordering=("record","position")
        constraints=[models.UniqueConstraint(fields=("record","position"),name="uq_bill_line_position"),models.CheckConstraint(condition=Q(quantity__gt=0)&Q(unit_amount__gte=0)&Q(discount_amount__gte=0)&Q(tax_amount__gte=0)&Q(line_total__gte=0),name="ck_bill_line_amounts")]
