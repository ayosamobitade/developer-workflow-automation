from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingCollectionAttempt(BillingTenantModel):
    collection=models.ForeignKey("billings.BillingCollection",on_delete=models.CASCADE,related_name="attempts")
    attempt_number=models.PositiveIntegerField()
    status=models.CharField(max_length=16,choices=[("pending","Pending"),("processing","Processing"),("succeeded","Succeeded"),("failed","Failed"),("abandoned","Abandoned")],default="pending")
    amount=models.DecimalField(max_digits=20,decimal_places=4)
    currency=models.CharField(max_length=3,default="NGN")
    payment_method_reference=models.CharField(max_length=120,blank=True)
    provider=models.CharField(max_length=80,blank=True)
    provider_reference=models.CharField(max_length=160,blank=True)
    idempotency_key=models.CharField(max_length=160,blank=True)
    requested_at=models.DateTimeField(null=True,blank=True)
    completed_at=models.DateTimeField(null=True,blank=True)
    failure_code=models.CharField(max_length=80,blank=True)
    failure_message=models.TextField(blank=True)
    response_payload=models.JSONField(default=dict,blank=True)
    class Meta:
     db_table="finance_billing_collection_attempts"
     constraints=[models.UniqueConstraint(fields=("collection","attempt_number"),name="uq_bill_collect_attempt_no"),models.CheckConstraint(condition=Q(amount__gt=0),name="ck_bill_collect_attempt_pos"),models.UniqueConstraint(fields=("organization","idempotency_key"),condition=~Q(idempotency_key=""),name="uq_bill_collect_attempt_idem")]
     indexes=[models.Index(fields=("organization","status","created_at"),name="ix_bill_collect_attempt_status")]
