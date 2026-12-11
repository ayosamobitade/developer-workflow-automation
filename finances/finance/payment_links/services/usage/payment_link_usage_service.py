from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)
from core.finance.payment_links.selectors.usage.payment_link_usage_selector import (
    get_active_payment_link_usage_records,
    get_beneficiary_payment_link_usage_records,
    get_customer_payment_link_usage_records,
    get_exhausted_payment_link_usage_records,
    get_global_payment_link_usage_records,
    get_inactive_payment_link_usage_records,
    get_payment_link_usage_amount_by_currency,
    get_payment_link_usage_by_id,
    get_payment_link_usage_by_id_or_raise,
    get_payment_link_usage_choices,
    get_payment_link_usage_count,
    get_payment_link_usage_exists,
    get_payment_link_usage_records,
    get_payment_link_usage_records_by_scope,
    get_payment_link_usage_records_by_scope_reference,
    get_payment_link_usage_records_by_status,
    get_payment_link_usage_records_for_context,
    get_payment_link_usage_records_for_currency,
    get_payment_link_usage_records_for_organization,
    get_payment_link_usage_records_for_organization_and_link,
    get_payment_link_usage_records_for_payment_link,
    get_payment_link_usage_records_never_used,
    get_payment_link_usage_records_not_reaching_any_limit,
    get_payment_link_usage_records_outside_period,
    get_payment_link_usage_records_reaching_any_limit,
    get_payment_link_usage_records_with_exhaustion_timestamp,
    get_payment_link_usage_records_with_limits,
    get_payment_link_usage_records_with_usage,
    get_payment_link_usage_records_within_period,
    get_payment_link_usage_records_within_usage_window,
    get_payment_link_usage_records_without_limits,
    get_payment_link_usage_records_without_usage,
    get_payment_link_usage_queryset,
    get_payment_link_usage_scope_counts,
    get_payment_link_usage_status_counts,
    get_payment_link_usage_totals,
    get_recent_payment_link_usage_records,
)


class PaymentLinkUsageService:
    """
    Manage payment-link usage buckets and enforce their configured limits.

    Usage counters are updated atomically under a row lock. Individual
    redemption records remain the source of truth; this service maintains
    the aggregate counters used for limit enforcement.
    """

    CREATE_FIELDS = {
        "organization_id",
        "context_id",
        "scope",
        "scope_reference",
        "status",
        "currency",
        "usage_count",
        "used_quantity",
        "used_amount",
        "usage_limit",
        "quantity_limit",
        "amount_limit",
        "period_start",
        "period_end",
        "first_used_at",
        "last_used_at",
        "exhausted_at",
        "metadata",
    }

    UPDATABLE_FIELDS = {
        "scope",
        "scope_reference",
        "status",
        "currency",
        "usage_limit",
        "quantity_limit",
        "amount_limit",
        "period_start",
        "period_end",
        "metadata",
    }

    COUNTER_FIELDS = {
        "usage_count",
        "used_quantity",
        "used_amount",
        "first_used_at",
        "last_used_at",
        "exhausted_at",
    }

    @staticmethod
    def get_queryset(
        *,
        select_related: bool = True,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_queryset(
            select_related=select_related,
        )

    @staticmethod
    def get_by_id(
        usage_id: UUID | str,
        *,
        queryset: QuerySet[PaymentLinkUsage] | None = None,
    ) -> PaymentLinkUsage | None:
        return get_payment_link_usage_by_id(
            usage_id,
            queryset=queryset,
        )

    @staticmethod
    def get_by_id_or_raise(
        usage_id: UUID | str,
        *,
        queryset: QuerySet[PaymentLinkUsage] | None = None,
    ) -> PaymentLinkUsage:
        return get_payment_link_usage_by_id_or_raise(
            usage_id,
            queryset=queryset,
        )

    @staticmethod
    def get_records(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records(**filters)

    @staticmethod
    def get_active_records(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_active_payment_link_usage_records(**filters)

    @staticmethod
    def get_exhausted_records(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_exhausted_payment_link_usage_records(**filters)

    @staticmethod
    def get_inactive_records(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_inactive_payment_link_usage_records(**filters)

    @staticmethod
    def get_records_for_scope(
        scope: str,
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_by_scope(
            scope,
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_global_records(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_global_payment_link_usage_records(**filters)

    @staticmethod
    def get_customer_records(
        scope_reference: str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_customer_payment_link_usage_records(
            scope_reference,
            **filters,
        )

    @staticmethod
    def get_beneficiary_records(
        scope_reference: str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_beneficiary_payment_link_usage_records(
            scope_reference,
            **filters,
        )

    @staticmethod
    def get_records_for_organization(
        organization_id: UUID | str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_for_organization(
            organization_id,
            **filters,
        )

    @staticmethod
    def get_records_for_context(
        context_id: UUID | str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_for_context(
            context_id,
            **filters,
        )

    @staticmethod
    def get_records_with_limits(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_with_limits(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_without_limits(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_without_limits(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_with_usage(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_with_usage(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_without_usage(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_without_usage(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_within_period(
        *,
        at: datetime | None = None,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_within_period(
            at=at,
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_outside_period(
        *,
        at: datetime | None = None,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_outside_period(
            at=at,
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_reaching_any_limit(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_reaching_any_limit(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_not_reaching_any_limit(
        *,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_not_reaching_any_limit(
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_for_currency(
        currency: str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_for_currency(
            currency,
            **filters,
        )

    @staticmethod
    def get_recent_records(
        *,
        days: int = 30,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_recent_payment_link_usage_records(
            days=days,
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_count(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        scope: str | None = None,
        status: str | None = None,
    ) -> int:
        return get_payment_link_usage_count(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            scope=scope,
            status=status,
        )

    @staticmethod
    def get_totals(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        scope: str | None = None,
        status: str | None = None,
    ) -> dict[str, int | Decimal]:
        return get_payment_link_usage_totals(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            scope=scope,
            status=status,
        )

    @staticmethod
    def get_status_counts(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> dict[str, int]:
        return get_payment_link_usage_status_counts(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @staticmethod
    def get_scope_counts(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
    ) -> dict[str, int]:
        return get_payment_link_usage_scope_counts(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @staticmethod
    def exists(
        *,
        usage_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        scope: str | None = None,
        scope_reference: str | None = None,
        status: str | None = None,
    ) -> bool:
        return get_payment_link_usage_exists(
            usage_id=usage_id,
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            scope=scope,
            scope_reference=scope_reference,
            status=status,
        )

    @staticmethod
    def get_choices() -> dict[str, list[tuple[str, str]]]:
        return get_payment_link_usage_choices()

    @staticmethod
    def get_records_by_status(
        status: str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_by_status(
            status,
            **filters,
        )

    @staticmethod
    def get_records_by_scope(
        scope: str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_by_scope(
            scope,
            **filters,
        )

    @staticmethod
    def get_records_for_payment_link(
        payment_link_id: UUID | str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_for_payment_link(
            payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_for_organization_and_link(
        organization_id: UUID | str,
        payment_link_id: UUID | str,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_for_organization_and_link(
            organization_id,
            payment_link_id,
            **filters,
        )

    @staticmethod
    def get_records_by_scope_reference(
        scope_reference: str,
        *,
        scope: str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_by_scope_reference(
            scope_reference,
            scope=scope,
            **filters,
        )

    @staticmethod
    def get_records_with_exhaustion_timestamp(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_with_exhaustion_timestamp(
            **filters,
        )

    @staticmethod
    def get_records_never_used(
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_never_used(**filters)

    @staticmethod
    def get_records_within_usage_window(
        *,
        start: datetime,
        end: datetime,
        payment_link_id: UUID | str | None = None,
        **filters: Any,
    ) -> QuerySet[PaymentLinkUsage]:
        return get_payment_link_usage_records_within_usage_window(
            start=start,
            end=end,
            payment_link_id=payment_link_id,
            **filters,
        )

    @staticmethod
    def get_amount_by_currency(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        status: str | None = None,
    ) -> dict[str, Decimal]:
        return get_payment_link_usage_amount_by_currency(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            status=status,
        )

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        payment_link_id: UUID | str,
        currency: str,
        **data: Any,
    ) -> PaymentLinkUsage:
        """
        Create a usage bucket for a payment link.

        Organization and context ownership are inherited from the payment
        link unless explicitly supplied. The resulting record is validated
        before it is persisted.
        """
        cls._validate_fields(data, cls.CREATE_FIELDS)

        if not payment_link_id:
            raise ValidationError(
                {"payment_link_id": "A payment link is required."}
            )

        if not currency:
            raise ValidationError(
                {"currency": "A currency is required."}
            )

        payment_link_model = (
            PaymentLinkUsage._meta.get_field("payment_link")
            .remote_field.model
        )

        try:
            payment_link = (
                payment_link_model.objects.select_for_update().get(
                    pk=payment_link_id,
                )
            )
        except payment_link_model.DoesNotExist as exc:
            raise ValidationError(
                {"payment_link_id": "The specified payment link does not exist."}
            ) from exc

        organization_id = data.pop(
            "organization_id",
            getattr(payment_link, "organization_id", None),
        )
        context_id = data.pop(
            "context_id",
            getattr(payment_link, "context_id", None),
        )

        if organization_id is None:
            raise ValidationError(
                {"organization_id": "The payment link must belong to an organization."}
            )

        normalized_currency = str(currency).strip().upper()

        usage = PaymentLinkUsage(
            payment_link=payment_link,
            organization_id=organization_id,
            context_id=context_id,
            currency=normalized_currency,
            **data,
        )

        usage.full_clean()
        try:
            usage.save(force_insert=True)
        except IntegrityError as exc:
            raise ValidationError(
                "A usage bucket with the same payment link, scope, reference, "
                "and period already exists."
            ) from exc

        return usage

    @classmethod
    @transaction.atomic
    def update(
        cls,
        usage_id: UUID | str,
        **updates: Any,
    ) -> PaymentLinkUsage:
        """
        Update usage-bucket configuration.

        Aggregate counters and their timestamps cannot be changed through
        this method. Use record_usage or reverse_usage for counter changes.
        """
        cls._validate_fields(updates, cls.UPDATABLE_FIELDS)

        usage = cls._get_locked_usage(usage_id)

        if usage.status == PaymentLinkUsage.Status.EXHAUSTED:
            raise ValidationError(
                {"status": "An exhausted usage bucket cannot be updated."}
            )

        if usage.status == PaymentLinkUsage.Status.INACTIVE:
            raise ValidationError(
                {"status": "An inactive usage bucket cannot be updated."}
            )

        cls._apply_updates(usage, updates)

        if "currency" in updates:
            usage.currency = str(usage.currency).strip().upper()

        usage.full_clean()
        usage.save()
        return usage

    @classmethod
    @transaction.atomic
    def record_usage(
        cls,
        usage_id: UUID | str,
        *,
        quantity: int = 1,
        amount: Decimal | int | float | str = Decimal("0.00"),
        usage_increment: int = 1,
        used_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentLinkUsage:
        """
        Atomically add successful usage to a bucket.

        The operation is rejected if the bucket is inactive, outside its
        configured period, or if any configured limit would be exceeded.
        """
        usage = cls._get_locked_usage(usage_id)
        timestamp = used_at if used_at is not None else timezone.now()

        quantity_value = cls._to_positive_integer(
            quantity,
            field="quantity",
            allow_zero=False,
        )
        increment_value = cls._to_positive_integer(
            usage_increment,
            field="usage_increment",
            allow_zero=False,
        )
        amount_value = cls._to_decimal(
            amount,
            field="amount",
        )

        if amount_value < Decimal("0.00"):
            raise ValidationError(
                {"amount": "The usage amount cannot be negative."}
            )

        if not isinstance(timestamp, datetime):
            raise ValidationError(
                {"used_at": "A valid usage timestamp is required."}
            )

        if metadata is not None and not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Usage metadata must be a dictionary."}
            )

        if usage.status != PaymentLinkUsage.Status.ACTIVE:
            raise ValidationError(
                {"status": "Only active usage buckets can record usage."}
            )

        if usage.period_start and timestamp < usage.period_start:
            raise ValidationError(
                {"used_at": "The usage timestamp is before the bucket period."}
            )

        if usage.period_end and timestamp >= usage.period_end:
            raise ValidationError(
                {"used_at": "The usage timestamp is outside the bucket period."}
            )

        cls._ensure_capacity(
            usage,
            quantity=quantity_value,
            amount=amount_value,
            usage_increment=increment_value,
        )

        if usage.first_used_at is None:
            usage.first_used_at = timestamp

        usage.last_used_at = timestamp
        usage.usage_count += increment_value
        usage.used_quantity += quantity_value
        usage.used_amount = (
            Decimal(usage.used_amount) + amount_value
        )

        if metadata:
            merged_metadata = dict(usage.metadata)
            merged_metadata.update(metadata)
            usage.metadata = merged_metadata

        if cls._has_reached_limit(usage):
            usage.status = PaymentLinkUsage.Status.EXHAUSTED
            usage.exhausted_at = timestamp

        usage.full_clean()
        usage.save()
        return usage

    @classmethod
    @transaction.atomic
    def reverse_usage(
        cls,
        usage_id: UUID | str,
        *,
        quantity: int = 1,
        amount: Decimal | int | float | str = Decimal("0.00"),
        usage_increment: int = 1,
        reversed_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentLinkUsage:
        """
        Reverse previously aggregated usage.

        This operation reduces the aggregate counters. It does not alter
        individual redemption records and should be called only when the
        corresponding redemption reversal has been successfully recorded.
        """
        usage = cls._get_locked_usage(usage_id)
        timestamp = reversed_at if reversed_at is not None else timezone.now()

        quantity_value = cls._to_positive_integer(
            quantity,
            field="quantity",
            allow_zero=False,
        )
        increment_value = cls._to_positive_integer(
            usage_increment,
            field="usage_increment",
            allow_zero=False,
        )
        amount_value = cls._to_decimal(
            amount,
            field="amount",
        )

        if amount_value < Decimal("0.00"):
            raise ValidationError(
                {"amount": "The reversal amount cannot be negative."}
            )

        if not isinstance(timestamp, datetime):
            raise ValidationError(
                {"reversed_at": "A valid reversal timestamp is required."}
            )

        if metadata is not None and not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Usage metadata must be a dictionary."}
            )

        if increment_value > usage.usage_count:
            raise ValidationError(
                {"usage_increment": "Cannot reverse more usage events than recorded."}
            )

        if quantity_value > usage.used_quantity:
            raise ValidationError(
                {"quantity": "Cannot reverse more quantity than recorded."}
            )

        if amount_value > usage.used_amount:
            raise ValidationError(
                {"amount": "Cannot reverse more amount than recorded."}
            )

        usage.usage_count -= increment_value
        usage.used_quantity -= quantity_value
        usage.used_amount -= amount_value

        if usage.usage_count == 0:
            usage.first_used_at = None
            usage.last_used_at = None
        elif usage.last_used_at is None or timestamp > usage.last_used_at:
            usage.last_used_at = timestamp

        if usage.status == PaymentLinkUsage.Status.EXHAUSTED:
            usage.status = PaymentLinkUsage.Status.ACTIVE
            usage.exhausted_at = None

        if metadata:
            merged_metadata = dict(usage.metadata)
            merged_metadata.update(metadata)
            usage.metadata = merged_metadata

        usage.full_clean()
        usage.save()
        return usage

    @classmethod
    @transaction.atomic
    def activate(cls, usage_id: UUID | str) -> PaymentLinkUsage:
        """Activate an inactive usage bucket."""
        usage = cls._get_locked_usage(usage_id)

        if usage.status != PaymentLinkUsage.Status.INACTIVE:
            raise ValidationError(
                {"status": "Only inactive usage buckets can be activated."}
            )

        if cls._has_reached_limit(usage):
            raise ValidationError(
                {"status": "A bucket that has reached a limit cannot be activated."}
            )

        usage.status = PaymentLinkUsage.Status.ACTIVE
        usage.exhausted_at = None
        usage.full_clean()
        usage.save(update_fields=["status", "exhausted_at", "updated_at"])
        return usage

    @classmethod
    @transaction.atomic
    def deactivate(cls, usage_id: UUID | str) -> PaymentLinkUsage:
        """Deactivate an active usage bucket."""
        usage = cls._get_locked_usage(usage_id)

        if usage.status != PaymentLinkUsage.Status.ACTIVE:
            raise ValidationError(
                {"status": "Only active usage buckets can be deactivated."}
            )

        usage.status = PaymentLinkUsage.Status.INACTIVE
        usage.exhausted_at = None
        usage.full_clean()
        usage.save(update_fields=["status", "exhausted_at", "updated_at"])
        return usage

    @classmethod
    @transaction.atomic
    def delete(cls, usage_id: UUID | str) -> None:
        """
        Delete a usage bucket that has never recorded usage.

        Buckets containing usage history are retained for auditability.
        """
        usage = cls._get_locked_usage(usage_id)

        if (
            usage.usage_count > 0
            or usage.used_quantity > 0
            or usage.used_amount > Decimal("0.00")
        ):
            raise ValidationError(
                {"usage": "Usage buckets with recorded usage cannot be deleted."}
            )

        usage.delete()

    @classmethod
    def _get_locked_usage(
        cls,
        usage_id: UUID | str,
    ) -> PaymentLinkUsage:
        if not usage_id:
            raise ValidationError(
                {"usage_id": "A usage record identifier is required."}
            )

        try:
            return (
                PaymentLinkUsage.objects.select_for_update()
                .select_related("payment_link")
                .get(pk=usage_id)
            )
        except PaymentLinkUsage.DoesNotExist as exc:
            raise PaymentLinkUsage.DoesNotExist(
                f"Payment link usage record '{usage_id}' does not exist."
            ) from exc

    @classmethod
    def _ensure_capacity(
        cls,
        usage: PaymentLinkUsage,
        *,
        quantity: int,
        amount: Decimal,
        usage_increment: int,
    ) -> None:
        if (
            usage.usage_limit is not None
            and usage.usage_count + usage_increment > usage.usage_limit
        ):
            raise ValidationError(
                {"usage_limit": "Recording this usage would exceed the usage limit."}
            )

        if (
            usage.quantity_limit is not None
            and usage.used_quantity + quantity > usage.quantity_limit
        ):
            raise ValidationError(
                {"quantity_limit": "Recording this usage would exceed the quantity limit."}
            )

        if (
            usage.amount_limit is not None
            and usage.used_amount + amount > usage.amount_limit
        ):
            raise ValidationError(
                {"amount_limit": "Recording this usage would exceed the amount limit."}
            )

    @staticmethod
    def _has_reached_limit(usage: PaymentLinkUsage) -> bool:
        return (
            usage.usage_limit_reached
            or usage.quantity_limit_reached
            or usage.amount_limit_reached
        )

    @staticmethod
    def _validate_fields(
        values: dict[str, Any],
        allowed_fields: set[str],
    ) -> None:
        invalid_fields = set(values) - allowed_fields

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be set through this operation."
                    for field in sorted(invalid_fields)
                }
            )

    @staticmethod
    def _apply_updates(
        instance: PaymentLinkUsage,
        updates: dict[str, Any],
    ) -> None:
        for field, value in updates.items():
            setattr(instance, field, value)

    @staticmethod
    def _to_decimal(
        value: Decimal | int | float | str,
        *,
        field: str,
    ) -> Decimal:
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError, ArithmeticError) as exc:
            raise ValidationError(
                {field: "A valid decimal amount is required."}
            ) from exc

        if not result.is_finite():
            raise ValidationError(
                {field: "The amount must be a finite decimal value."}
            )

        return result.quantize(Decimal("0.01"))

    @staticmethod
    def _to_positive_integer(
        value: Any,
        *,
        field: str,
        allow_zero: bool,
    ) -> int:
        if isinstance(value, bool):
            raise ValidationError(
                {field: "A valid integer value is required."}
            )

        try:
            result = int(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValidationError(
                {field: "A valid integer value is required."}
            ) from exc

        if str(value).strip() not in {str(result), f"+{result}"}:
            raise ValidationError(
                {field: "A whole integer value is required."}
            )

        minimum = 0 if allow_zero else 1
        if result < minimum:
            raise ValidationError(
                {field: f"The value must be at least {minimum}."}
            )

        return result