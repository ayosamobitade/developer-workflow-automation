from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
import uuid

class BillingTenantModel(models.Model):
    """Tenant-owned billing entity; owner organization is distinct from billed party."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization=models.ForeignKey("core_organizations.Organization",on_delete=models.PROTECT,related_name="bill_%(class)s",db_index=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="billing_%(class)s_created")
    updated_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="billing_%(class)s_updated")
    created_at=models.DateTimeField(auto_now_add=True,db_index=True)
    updated_at=models.DateTimeField(auto_now=True)
    def clean(self):
        super().clean()
        errors={}
        for field in self._meta.fields:
            if isinstance(field,models.ForeignKey) and field.name!="organization":
                obj=getattr(self,field.name,None)
                if obj is not None and hasattr(obj,"organization_id") and obj.organization_id!=self.organization_id:
                    errors[field.name]="Related billing records must belong to the same organization."
        if errors: raise ValidationError(errors)
    class Meta: abstract=True
