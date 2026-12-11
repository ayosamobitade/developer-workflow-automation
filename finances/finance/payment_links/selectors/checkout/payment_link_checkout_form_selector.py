from datetime import date, datetime, time, timedelta

from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)


class PaymentLinkCheckoutFormSelector:
    """
    Query and retrieval operations for payment link checkout forms.

    Provides tenant-scoped retrieval, filtering, reporting, and export
    querysets while keeping query construction out of service operations.
    """

    model = PaymentLinkCheckoutForm

    @classmethod
    def base_queryset(cls):
        return cls.model.objects.select_related(
            "checkout",
            "checkout__payment_link",
        ).prefetch_related("fields")

    @classmethod
    def _scope_queryset(
        cls,
        queryset,
        organization_id=None,
        context_id=None,
    ):
        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset

    @staticmethod
    def _normalize_limit(limit):
        if limit is None:
            return None

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("Limit must be a non-negative integer.")

        if limit < 0:
            raise ValueError("Limit must be a non-negative integer.")

        return limit

    @staticmethod
    def _normalize_values(values):
        if values is None:
            return ()

        if isinstance(values, str):
            return (values,) if values else ()

        try:
            normalized = tuple(value for value in values if value)
        except TypeError as exc:
            raise ValueError("Expected an iterable of values.") from exc

        return normalized

    @staticmethod
    def _validate_date_range(start, end):
        if start is not None and end is not None and start > end:
            raise ValueError("The start date must not be later than the end date.")

    @classmethod
    def _apply_limit(cls, queryset, limit):
        normalized_limit = cls._normalize_limit(limit)

        if normalized_limit is None:
            return queryset

        return queryset[:normalized_limit]

    @classmethod
    def get_by_id(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(pk=form_id).first()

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
        ).filter(checkout_id=checkout_id).first()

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
        ).filter(
            checkout__payment_link_id=payment_link_id,
        )

    @classmethod
    def get_all(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_by_organization(cls, organization_id, *, limit=None):
        return cls.get_all(
            organization_id=organization_id,
            limit=limit,
        )

    @classmethod
    def get_by_context(
        cls,
        context_id,
        organization_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_without_context(
        cls,
        organization_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
        ).filter(context_id__isnull=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_by_status(
        cls,
        status,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(status=status).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_by_statuses(
        cls,
        statuses,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        normalized_statuses = cls._normalize_values(statuses)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if normalized_statuses:
            queryset = queryset.filter(status__in=normalized_statuses)
        else:
            queryset = queryset.none()

        return cls._apply_limit(
            queryset.order_by("-created_at"),
            limit,
        )

    @classmethod
    def get_active(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_status(
            cls.model.Status.ACTIVE,
            organization_id,
            context_id,
            limit=limit,
        ).filter(is_enabled=True)

    @classmethod
    def get_inactive(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_status(
            cls.model.Status.INACTIVE,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_archived(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_status(
            cls.model.Status.ARCHIVED,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_enabled(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_enabled=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_disabled(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_enabled=False).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_accepting_submissions(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            status=cls.model.Status.ACTIVE,
            is_enabled=True,
            checkout__isnull=False,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_required(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_required=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_optional(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(is_required=False).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_by_layout(
        cls,
        layout,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(layout=layout).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_single_column(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_layout(
            cls.model.Layout.SINGLE_COLUMN,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_two_column(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_layout(
            cls.model.Layout.TWO_COLUMN,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_by_submission_mode(
        cls,
        submission_mode,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            submission_mode=submission_mode,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_inline(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_submission_mode(
            cls.model.SubmissionMode.INLINE,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_multi_step(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_by_submission_mode(
            cls.model.SubmissionMode.MULTI_STEP,
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_allowing_customer_edits(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            allow_customer_to_edit=True,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_progress_indicator(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            show_progress_indicator=True,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_blur_validation(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(validate_on_blur=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_submit_validation(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(validate_on_submit=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_fields(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(fields__isnull=False).distinct().order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_without_fields(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(fields__isnull=True).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_active_fields(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            fields__status="ACTIVE",
            fields__is_visible=True,
        ).distinct().order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_required_fields(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            fields__status="ACTIVE",
            fields__is_visible=True,
            fields__is_required=True,
        ).distinct().order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def filter_forms(
        cls,
        *,
        organization_id=None,
        context_id=None,
        checkout_id=None,
        payment_link_id=None,
        statuses=None,
        status=None,
        is_enabled=None,
        is_required=None,
        layout=None,
        layouts=None,
        submission_mode=None,
        submission_modes=None,
        allow_customer_to_edit=None,
        show_progress_indicator=None,
        validate_on_blur=None,
        validate_on_submit=None,
        has_fields=None,
        has_active_fields=None,
        has_required_fields=None,
        created_after=None,
        created_before=None,
        updated_after=None,
        updated_before=None,
        search=None,
        limit=None,
        ordering=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                checkout__payment_link_id=payment_link_id,
            )

        if status is not None:
            queryset = queryset.filter(status=status)

        normalized_statuses = cls._normalize_values(statuses)
        if normalized_statuses:
            queryset = queryset.filter(status__in=normalized_statuses)

        if is_enabled is not None:
            queryset = queryset.filter(is_enabled=is_enabled)

        if is_required is not None:
            queryset = queryset.filter(is_required=is_required)

        if layout is not None:
            queryset = queryset.filter(layout=layout)

        normalized_layouts = cls._normalize_values(layouts)
        if normalized_layouts:
            queryset = queryset.filter(layout__in=normalized_layouts)

        if submission_mode is not None:
            queryset = queryset.filter(
                submission_mode=submission_mode,
            )

        normalized_submission_modes = cls._normalize_values(
            submission_modes,
        )
        if normalized_submission_modes:
            queryset = queryset.filter(
                submission_mode__in=normalized_submission_modes,
            )

        if allow_customer_to_edit is not None:
            queryset = queryset.filter(
                allow_customer_to_edit=allow_customer_to_edit,
            )

        if show_progress_indicator is not None:
            queryset = queryset.filter(
                show_progress_indicator=show_progress_indicator,
            )

        if validate_on_blur is not None:
            queryset = queryset.filter(
                validate_on_blur=validate_on_blur,
            )

        if validate_on_submit is not None:
            queryset = queryset.filter(
                validate_on_submit=validate_on_submit,
            )

        if has_fields is True:
            queryset = queryset.filter(fields__isnull=False)
        elif has_fields is False:
            queryset = queryset.filter(fields__isnull=True)

        if has_active_fields is True:
            queryset = queryset.filter(
                fields__status="ACTIVE",
                fields__is_visible=True,
            )
        elif has_active_fields is False:
            queryset = queryset.exclude(
                fields__status="ACTIVE",
                fields__is_visible=True,
            )

        if has_required_fields is True:
            queryset = queryset.filter(
                fields__status="ACTIVE",
                fields__is_visible=True,
                fields__is_required=True,
            )
        elif has_required_fields is False:
            queryset = queryset.exclude(
                fields__status="ACTIVE",
                fields__is_visible=True,
                fields__is_required=True,
            )

        self._validate_date_range(created_after, created_before)
        self._validate_date_range(updated_after, updated_before)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        if updated_after is not None:
            queryset = queryset.filter(updated_at__gte=updated_after)

        if updated_before is not None:
            queryset = queryset.filter(updated_at__lte=updated_before)

        if search:
            search_query = str(search).strip()
            if search_query:
                queryset = queryset.filter(
                    Q(name__icontains=search_query)
                    | Q(description__icontains=search_query)
                    | Q(submit_button_label__icontains=search_query)
                    | Q(success_message__icontains=search_query)
                    | Q(checkout__payment_link__reference__icontains=search_query)
                )

        queryset = queryset.distinct()

        if ordering:
            allowed_ordering = {
                "created_at",
                "-created_at",
                "updated_at",
                "-updated_at",
                "name",
                "-name",
                "status",
                "-status",
            }
            ordering_fields = (
                [ordering] if isinstance(ordering, str) else list(ordering)
            )
            valid_ordering = [
                value
                for value in ordering_fields
                if value in allowed_ordering
            ]
            if valid_ordering:
                queryset = queryset.order_by(*valid_ordering)
        else:
            queryset = queryset.order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_recent(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_recent_active(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        return cls.get_active(
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(checkout_id=checkout_id).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        queryset = cls.get_by_payment_link(
            payment_link_id,
            organization_id,
            context_id,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_created_between(
        cls,
        start,
        end,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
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

        return cls._apply_limit(
            queryset.order_by("-created_at"),
            limit,
        )

    @classmethod
    def get_created_on_date(
        cls,
        target_date,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        if isinstance(target_date, datetime) or not isinstance(target_date, date):
            raise ValueError("A date value is required.")

        start = timezone.make_aware(
            datetime.combine(target_date, time.min),
        )
        end = timezone.make_aware(
            datetime.combine(target_date + timedelta(days=1), time.min),
        )

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            created_at__gte=start,
            created_at__lt=end,
        ).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_created_today(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.get_created_on_date(
            timezone.localdate(),
            organization_id,
            context_id,
            limit=limit,
        )

    @classmethod
    def get_for_checkout_ids(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ):
        normalized_ids = cls._normalize_values(checkout_ids)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if not normalized_ids:
            return queryset.none()

        return queryset.filter(
            checkout_id__in=normalized_ids,
        ).order_by("-created_at")

    @classmethod
    def get_for_payment_link_ids(
        cls,
        payment_link_ids,
        organization_id=None,
        context_id=None,
    ):
        normalized_ids = cls._normalize_values(payment_link_ids)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        if not normalized_ids:
            return queryset.none()

        return queryset.filter(
            checkout__payment_link_id__in=normalized_ids,
        ).order_by("-created_at")

    @classmethod
    def get_with_settings(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).exclude(settings={}).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def get_with_metadata(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).exclude(metadata={}).order_by("-created_at")

        return cls._apply_limit(queryset, limit)

    @classmethod
    def count_by_status(cls, organization_id, context_id=None):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return {
            item["status"]: item["total"]
            for item in queryset.values("status").annotate(
                total=Count("id"),
            )
        }

    @classmethod
    def count_by_layout(cls, organization_id, context_id=None):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return {
            item["layout"]: item["total"]
            for item in queryset.values("layout").annotate(
                total=Count("id"),
            )
        }

    @classmethod
    def count_by_submission_mode(cls, organization_id, context_id=None):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return {
            item["submission_mode"]: item["total"]
            for item in queryset.values("submission_mode").annotate(
                total=Count("id"),
            )
        }

    @classmethod
    def get_distinct_statuses(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return queryset.order_by().values_list(
            "status",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_layouts(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return queryset.order_by().values_list(
            "layout",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_submission_modes(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        return queryset.order_by().values_list(
            "submission_mode",
            flat=True,
        ).distinct()

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        *,
        statuses=None,
        layouts=None,
        submission_modes=None,
        created_after=None,
        created_before=None,
        include_archived=False,
    ):
        if organization_id is None:
            raise ValueError("Organization ID is required for form export.")

        cls._validate_date_range(created_after, created_before)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        )

        normalized_statuses = cls._normalize_values(statuses)
        if normalized_statuses:
            queryset = queryset.filter(status__in=normalized_statuses)
        elif not include_archived:
            queryset = queryset.exclude(
                status=cls.model.Status.ARCHIVED,
            )

        normalized_layouts = cls._normalize_values(layouts)
        if normalized_layouts:
            queryset = queryset.filter(layout__in=normalized_layouts)

        normalized_submission_modes = cls._normalize_values(
            submission_modes,
        )
        if normalized_submission_modes:
            queryset = queryset.filter(
                submission_mode__in=normalized_submission_modes,
            )

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        return queryset.order_by("-created_at")

    @classmethod
    def get_activity_summary(cls, organization_id, context_id=None):
        if organization_id is None:
            raise ValueError("Organization ID is required for activity summary.")

        queryset = cls._scope_queryset(
            cls.model.objects.all(),
            organization_id,
            context_id,
        )

        summary = queryset.aggregate(
            total=Count("id"),
            active=Count(
                "id",
                filter=Q(
                    status=cls.model.Status.ACTIVE,
                    is_enabled=True,
                ),
            ),
            inactive=Count(
                "id",
                filter=Q(status=cls.model.Status.INACTIVE),
            ),
            archived=Count(
                "id",
                filter=Q(status=cls.model.Status.ARCHIVED),
            ),
            enabled=Count(
                "id",
                filter=Q(is_enabled=True),
            ),
            disabled=Count(
                "id",
                filter=Q(is_enabled=False),
            ),
            required=Count(
                "id",
                filter=Q(is_required=True),
            ),
            multi_step=Count(
                "id",
                filter=Q(
                    submission_mode=cls.model.SubmissionMode.MULTI_STEP,
                ),
            ),
            single_column=Count(
                "id",
                filter=Q(layout=cls.model.Layout.SINGLE_COLUMN),
            ),
            two_column=Count(
                "id",
                filter=Q(layout=cls.model.Layout.TWO_COLUMN),
            ),
        )

        summary["with_fields"] = queryset.filter(
            fields__isnull=False,
        ).distinct().count()

        summary["without_fields"] = queryset.filter(
            fields__isnull=True,
        ).count()

        summary["with_required_fields"] = queryset.filter(
            fields__status="ACTIVE",
            fields__is_visible=True,
            fields__is_required=True,
        ).distinct().count()

        return summary

    @classmethod
    def get_queryset_for_submission_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError(
                "Organization ID is required for submission review."
            )

        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            status=cls.model.Status.ACTIVE,
            is_enabled=True,
        ).order_by("-updated_at")

    @classmethod
    def get_queryset_for_configuration_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError(
                "Organization ID is required for configuration review."
            )

        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).order_by("-updated_at")

    @classmethod
    def get_queryset_for_field_review(
        cls,
        organization_id,
        context_id=None,
    ):
        if organization_id is None:
            raise ValueError(
                "Organization ID is required for field review."
            )

        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id,
            context_id,
        ).filter(
            fields__isnull=False,
        ).distinct().order_by("-updated_at")