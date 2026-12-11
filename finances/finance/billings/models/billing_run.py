from django.db import models
from .base import BillingTenantModel

class BillingRun(BillingTenantModel):
    """Batch execution for recurring billing, period close, manual runs or retries."""
    reference=models.CharField(max_length=100)
    run_type=models.CharField(max_length=20,choices=[("recurring","Recurring"),("period_close","Period close"),("manual","Manual"),("retry","Retry")],default="manual")
    status=models.CharField(max_length=24,choices=[("draft","Draft"),("queued","Queued"),("running","Running"),("completed","Completed"),("completed_with_errors","Completed with errors"),("failed","Failed"),("cancelled","Cancelled")],default="draft")
    period=models.ForeignKey("billings.BillingPeriod",null=True,blank=True,on_delete=models.PROTECT,related_name="runs")
    parameters=models.JSONField(default=dict,blank=True)
    total_items=models.PositiveIntegerField(default=0)
    processed_items=models.PositiveIntegerField(default=0)
    successful_items=models.PositiveIntegerField(default=0)
    failed_items=models.PositiveIntegerField(default=0)
    started_at=models.DateTimeField(null=True,blank=True)
    finished_at=models.DateTimeField(null=True,blank=True)
    error_summary=models.TextField(blank=True)
    class Meta:
        db_table="finance_billing_runs"
        constraints=[models.UniqueConstraint(fields=("organization","reference"),name="uq_bill_run_ref")]
        indexes=[models.Index(fields=("organization","status","created_at"),name="ix_bill_run_status_date")]
