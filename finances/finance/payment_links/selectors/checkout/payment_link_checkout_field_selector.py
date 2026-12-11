from datetime import date, datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)


class PaymentLinkCheckoutFieldSelector:
    """Query and retrieval operations for payment link checkout fields."""

    model = PaymentLinkCheckoutField

    @classmethod
    def base_queryset(cls):
        return cls.model.objects.select_related(
            "form",
            "form__checkout",
            "form__checkout__payment_link",
        )

    @classmethod
    def _scope_queryset(
        cls,
        queryset,
        organization_id=None,
        context_id=None,
    ):
        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset

    @staticmethod
    def _normalize_limit(limit):
        if limit is None:
            return None

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer or None.")

        return limit

    @staticmethod
    def _normalize_values(values):
        if values is None:
            return ()

        if isinstance(values, str):
            values = (values,)

        try:
            return tuple(value for value in values if value)
        except TypeError as exc:
            raise ValueError("Expected a string or iterable of values.") from exc

    @staticmethod
    def _validate_date_range(start, end):
        if start is not None and end is not None and start > end:
            raise ValueError("start must be less than or equal to end.")

    @classmethod
    def get_by_id(
        cls,
        field_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(pk=field_id).first()

    @classmethod
    def get_all(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

    @classmethod
    def get_by_organization(cls, organization_id, context_id=None):
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_context(cls, organization_id, context_id):
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_without_context(cls, organization_id):
        return cls.base_queryset().filter(
            organization_id=organization_id,
            context_id__isnull=True,
        )

    @classmethod
    def get_by_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(form_id=form_id)

    @classmethod
    def get_by_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(form__checkout_id=checkout_id)

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(form__checkout__payment_link_id=payment_link_id)

    @classmethod
    def get_by_field_key(
        cls,
        form_id,
        field_key,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            form_id=form_id,
            field_key=field_key,
        ).first()

    @classmethod
    def get_by_status(
        cls,
        status,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(status=status)

    @classmethod
    def get_active(cls, organization_id=None, context_id=None):
        return cls.get_by_status(
            PaymentLinkCheckoutField.Status.ACTIVE,
            organization_id,
            context_id,
        )

    @classmethod
    def get_inactive(cls, organization_id=None, context_id=None):
        return cls.get_by_status(
            PaymentLinkCheckoutField.Status.INACTIVE,
            organization_id,
            context_id,
        )

    @classmethod
    def get_archived(cls, organization_id=None, context_id=None):
        return cls.get_by_status(
            PaymentLinkCheckoutField.Status.ARCHIVED,
            organization_id,
            context_id,
        )

    @classmethod
    def get_by_field_type(
        cls,
        field_type,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(field_type=field_type)

    @classmethod
    def get_by_field_types(
        cls,
        field_types,
        organization_id=None,
        context_id=None,
    ):
        values = cls._normalize_values(field_types)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        return queryset.filter(field_type__in=values) if values else queryset.none()

    @classmethod
    def get_selection_fields(cls, organization_id=None, context_id=None):
        return cls.get_by_field_types(
            (
                PaymentLinkCheckoutField.FieldType.SELECT,
                PaymentLinkCheckoutField.FieldType.RADIO,
                PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
            ),
            organization_id,
            context_id,
        )

    @classmethod
    def get_file_fields(cls, organization_id=None, context_id=None):
        return cls.get_by_field_type(
            PaymentLinkCheckoutField.FieldType.FILE,
            organization_id,
            context_id,
        )

    @classmethod
    def get_visible(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_visible=True)

    @classmethod
    def get_hidden(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_visible=False)

    @classmethod
    def get_required(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_required=True)

    @classmethod
    def get_optional(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_required=False)

    @classmethod
    def get_read_only(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_read_only=True)

    @classmethod
    def get_customer_editable(cls, organization_id=None, context_id=None):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            is_customer_editable=True,
            is_read_only=False,
        )

    @classmethod
    def get_by_width(
        cls,
        width,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(width=width)

    @classmethod
    def get_with_length_constraints(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            Q(min_length__isnull=False)
            | Q(max_length__isnull=False)
        )

    @classmethod
    def get_with_value_constraints(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            Q(minimum_value__isnull=False)
            | Q(maximum_value__isnull=False)
        )

    @classmethod
    def get_with_options(cls, organization_id=None, context_id=None):
        return cls.get_selection_fields(
            organization_id,
            context_id,
        )

    @classmethod
    def get_with_file_restrictions(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls.get_file_fields(
            organization_id,
            context_id,
        ).filter(
            Q(allowed_extensions__gt=[])
            | Q(max_file_size_mb__isnull=False)
        )

    @classmethod
    def filter_fields(
        cls,
        *,
        organization_id=None,
        context_id=None,
        form_id=None,
        checkout_id=None,
        payment_link_id=None,
        statuses=None,
        field_type=None,
        field_types=None,
        width=None,
        widths=None,
        is_active=None,
        is_visible=None,
        is_required=None,
        is_read_only=None,
        is_customer_editable=None,
        supports_options=None,
        supports_file_upload=None,
        has_length_constraints=None,
        has_value_constraints=None,
        position_min=None,
        position_max=None,
        created_after=None,
        created_before=None,
        updated_after=None,
        updated_before=None,
        search=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if form_id is not None:
            queryset = queryset.filter(form_id=form_id)

        if checkout_id is not None:
            queryset = queryset.filter(form__checkout_id=checkout_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                form__checkout__payment_link_id=payment_link_id
            )

        statuses = cls._normalize_values(statuses)
        if statuses:
            queryset = queryset.filter(status__in=statuses)

        if field_type is not None:
            queryset = queryset.filter(field_type=field_type)

        field_types = cls._normalize_values(field_types)
        if field_types:
            queryset = queryset.filter(field_type__in=field_types)

        if width is not None:
            queryset = queryset.filter(width=width)

        widths = cls._normalize_values(widths)
        if widths:
            queryset = queryset.filter(width__in=widths)

        boolean_filters = {
            "is_active": ("status", PaymentLinkCheckoutField.Status.ACTIVE),
            "is_visible": ("is_visible", is_visible),
            "is_required": ("is_required", is_required),
            "is_read_only": ("is_read_only", is_read_only),
            "is_customer_editable": (
                "is_customer_editable",
                is_customer_editable,
            ),
        }

        if is_active is not None:
            if is_active:
                queryset = queryset.filter(
                    status=PaymentLinkCheckoutField.Status.ACTIVE
                )
            else:
                queryset = queryset.exclude(
                    status=PaymentLinkCheckoutField.Status.ACTIVE
                )

        for field_name, (lookup, value) in boolean_filters.items():
            if field_name == "is_active" or value is None:
                continue
            queryset = queryset.filter(**{lookup: value})

        if supports_options is not None:
            selection_types = (
                PaymentLinkCheckoutField.FieldType.SELECT,
                PaymentLinkCheckoutField.FieldType.RADIO,
                PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
            )
            if supports_options:
                queryset = queryset.filter(field_type__in=selection_types)
            else:
                queryset = queryset.exclude(field_type__in=selection_types)

        if supports_file_upload is not None:
            if supports_file_upload:
                queryset = queryset.filter(
                    field_type=PaymentLinkCheckoutField.FieldType.FILE
                )
            else:
                queryset = queryset.exclude(
                    field_type=PaymentLinkCheckoutField.FieldType.FILE
                )

        if has_length_constraints is not None:
            length_query = (
                Q(min_length__isnull=False)
                | Q(max_length__isnull=False)
            )
            queryset = queryset.filter(
                length_query if has_length_constraints else ~length_query
            )

        if has_value_constraints is not None:
            value_query = (
                Q(minimum_value__isnull=False)
                | Q(maximum_value__isnull=False)
            )
            queryset = queryset.filter(
                value_query if has_value_constraints else ~value_query
            )

        if position_min is not None:
            queryset = queryset.filter(position__gte=position_min)

        if position_max is not None:
            queryset = queryset.filter(position__lte=position_max)

        date_filters = (
            ("created_at__gte", created_after),
            ("created_at__lte", created_before),
            ("updated_at__gte", updated_after),
            ("updated_at__lte", updated_before),
        )
        for lookup, value in date_filters:
            if value is not None:
                queryset = queryset.filter(**{lookup: value})

        if search:
            search = search.strip()
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search)
                    | Q(label__icontains=search)
                    | Q(field_key__icontains=search)
                    | Q(placeholder__icontains=search)
                    | Q(help_text__icontains=search)
                )

        return queryset

    @classmethod
    def get_recent(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).order_by("-created_at")

        return queryset if limit is None else queryset[:limit]

    @classmethod
    def get_recent_active(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls.get_active(
            organization_id,
            context_id,
        ).order_by("-created_at")

        return queryset if limit is None else queryset[:limit]

    @classmethod
    def get_recent_for_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls.get_by_form(
            form_id,
            organization_id,
            context_id,
        ).order_by("-created_at")

        return queryset if limit is None else queryset[:limit]

    @classmethod
    def get_recent_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls.get_by_checkout(
            checkout_id,
            organization_id,
            context_id,
        ).order_by("-created_at")

        return queryset if limit is None else queryset[:limit]

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls.get_by_payment_link(
            payment_link_id,
            organization_id,
            context_id,
        ).order_by("-created_at")

        return queryset if limit is None else queryset[:limit]

    @classmethod
    def get_with_default_value(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).exclude(default_value="")

    @classmethod
    def get_with_validation_rules(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).exclude(validation_rules={})

    @classmethod
    def get_with_conditional_rules(
        cls,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).exclude(conditional_rules={})

    @classmethod
    def get_created_between(
        cls,
        start,
        end,
        organization_id=None,
        context_id=None,
    ):
        cls._validate_date_range(start, end)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if start is not None:
            queryset = queryset.filter(created_at__gte=start)

        if end is not None:
            queryset = queryset.filter(created_at__lte=end)

        return queryset

    @classmethod
    def get_created_on_date(
        cls,
        target_date,
        organization_id=None,
        context_id=None,
    ):
        if isinstance(target_date, datetime):
            target_date = timezone.localtime(target_date).date() if timezone.is_aware(
                target_date
            ) else target_date.date()

        if not isinstance(target_date, date):
            raise ValueError("target_date must be a date or datetime.")

        start = timezone.make_aware(
            datetime.combine(target_date, time.min)
        ) if timezone.is_naive(datetime.combine(target_date, time.min)) else datetime.combine(
            target_date,
            time.min,
        )
        end = start + timedelta(days=1)

        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            created_at__gte=start,
            created_at__lt=end,
        )

    @classmethod
    def get_created_today(cls, organization_id=None, context_id=None):
        return cls.get_created_on_date(
            timezone.localdate(),
            organization_id,
            context_id,
        )

    @classmethod
    def get_for_form_ids(
        cls,
        form_ids,
        organization_id=None,
        context_id=None,
    ):
        values = cls._normalize_values(form_ids)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        return queryset.filter(form_id__in=values) if values else queryset.none()

    @classmethod
    def get_for_checkout_ids(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ):
        values = cls._normalize_values(checkout_ids)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        return (
            queryset.filter(form__checkout_id__in=values)
            if values
            else queryset.none()
        )

    @classmethod
    def get_for_payment_link_ids(
        cls,
        payment_link_ids,
        organization_id=None,
        context_id=None,
    ):
        values = cls._normalize_values(payment_link_ids)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        return (
            queryset.filter(
                form__checkout__payment_link_id__in=values
            )
            if values
            else queryset.none()
        )

    @classmethod
    def count_by_status(cls, organization_id=None, context_id=None):
        return dict(
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            ).values_list("status").annotate(total=Count("id"))
        )

    @classmethod
    def count_by_field_type(cls, organization_id=None, context_id=None):
        return dict(
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            ).values_list("field_type").annotate(total=Count("id"))
        )

    @classmethod
    def count_by_width(cls, organization_id=None, context_id=None):
        return dict(
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            ).values_list("width").annotate(total=Count("id"))
        )

    @classmethod
    def get_distinct_field_types(cls, organization_id=None, context_id=None):
        return (
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            )
            .order_by()
            .values_list("field_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_statuses(cls, organization_id=None, context_id=None):
        return (
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            )
            .order_by()
            .values_list("status", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_widths(cls, organization_id=None, context_id=None):
        return (
            cls._scope_queryset(
                cls.base_queryset(),
                organization_id,
                context_id,
            )
            .order_by()
            .values_list("width", flat=True)
            .distinct()
        )

    @classmethod
    def get_latest_for_forms(
        cls,
        form_ids,
        organization_id=None,
        context_id=None,
    ):
        values = cls._normalize_values(form_ids)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if not values:
            return queryset.none()

        return queryset.filter(
            form_id__in=values
        ).order_by(
            "form_id",
            "-created_at",
            "-pk",
        ).distinct("form_id")

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        form_id=None,
        statuses=None,
        field_types=None,
        created_after=None,
        created_before=None,
        include_archived=True,
    ):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if form_id is not None:
            queryset = queryset.filter(form_id=form_id)

        statuses = cls._normalize_values(statuses)
        if statuses:
            queryset = queryset.filter(status__in=statuses)
        elif not include_archived:
            queryset = queryset.exclude(
                status=PaymentLinkCheckoutField.Status.ARCHIVED
            )

        field_types = cls._normalize_values(field_types)
        if field_types:
            queryset = queryset.filter(field_type__in=field_types)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        return queryset.order_by("form_id", "position", "created_at")

    @classmethod
    def get_activity_summary(cls, organization_id, context_id=None):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        aggregates = queryset.aggregate(
            total=Count("id"),
            active=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutField.Status.ACTIVE),
            ),
            inactive=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutField.Status.INACTIVE),
            ),
            archived=Count(
                "id",
                filter=Q(status=PaymentLinkCheckoutField.Status.ARCHIVED),
            ),
            required=Count("id", filter=Q(is_required=True)),
            visible=Count("id", filter=Q(is_visible=True)),
            file_fields=Count(
                "id",
                filter=Q(field_type=PaymentLinkCheckoutField.FieldType.FILE),
            ),
            selection_fields=Count(
                "id",
                filter=Q(
                    field_type__in=(
                        PaymentLinkCheckoutField.FieldType.SELECT,
                        PaymentLinkCheckoutField.FieldType.RADIO,
                        PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
                    )
                ),
            ),
            unique_forms=Count("form_id", distinct=True),
        )

        return aggregates

    @classmethod
    def get_queryset_for_active_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        return cls.get_active(
            organization_id,
            context_id,
        ).order_by("-updated_at", "position")

    @classmethod
    def get_queryset_for_required_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        return cls.get_required(
            organization_id,
            context_id,
        ).order_by("-updated_at", "position")

    @classmethod
    def get_queryset_for_file_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        return cls.get_file_fields(
            organization_id,
            context_id,
        ).order_by("-updated_at", "position")

    @classmethod
    def get_queryset_for_selection_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError("organization_id is required.")

        return cls.get_selection_fields(
            organization_id,
            context_id,
        ).order_by("-updated_at", "position")