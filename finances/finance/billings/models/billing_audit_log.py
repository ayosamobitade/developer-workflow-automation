from django.conf import settings
from django.db import models
from django.db.models import F, Q
from .base import BillingTenantModel

class BillingAuditLog(BillingTenantModel):
    action=models.CharField(max_length=12,choices=[("create","Create"),("update","Update"),("delete","Delete"),("issue","Issue"),("approve","Approve"),("apply","Apply"),("void","Void"),("export","Export"),("access","Access")])
    resource_type=models.CharField(max_length=80)
    resource_id=models.CharField(max_length=100)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="billing_audit_entries")
    occurred_at=models.DateTimeField()
    request_id=models.CharField(max_length=100,blank=True)
    ip_address=models.GenericIPAddressField(null=True,blank=True)
    user_agent=models.CharField(max_length=512,blank=True)
    before_state=models.JSONField(null=True,blank=True)
    after_state=models.JSONField(null=True,blank=True)
    reason=models.TextField(blank=True)
    class Meta:
     db_table="finance_billing_audit_logs"
     ordering=("-occurred_at",)
     indexes=[models.Index(fields=("organization","resource_type","resource_id","occurred_at"),name="ix_bill_audit_resource"),models.Index(fields=("organization","actor","occurred_at"),name="ix_bill_audit_actor")]
