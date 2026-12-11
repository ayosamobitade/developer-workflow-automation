from datetime import date, datetime, time, timedelta

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_customization import (
    PaymentLinkCheckoutCustomization,
)


class PaymentLinkCheckoutCustomizationSelector:
    """
    Provides optimized, reusable queries for payment link checkout
    customizations.

    Organization and context filters are available throughout the selector
    to support tenant-scoped access.
    """

    @staticmethod
    def base_queryset() -> QuerySet:
        return PaymentLinkCheckoutCustomization.objects.select_related(
            "checkout",
            "checkout__payment_link",
        )

    @staticmethod
    def _scope_queryset(
        queryset: QuerySet,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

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
            values = (values,)

        return tuple(value for value in values if value)

    @classmethod
    def get_by_id(
        cls,
        customization_id,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(pk=customization_id).first()

    @classmethod
    def get_all(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.order_by("-created_at")

    @classmethod
    def get_by_organization(
        cls,
        organization_id,
        context_id=None,
    ) -> QuerySet:
        queryset = cls.base_queryset().filter(
            organization_id=organization_id,
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.order_by("-created_at")

    @classmethod
    def get_by_context(
        cls,
        organization_id,
        context_id,
    ) -> QuerySet:
        return cls.base_queryset().filter(
            organization_id=organization_id,
            context_id=context_id,
        ).order_by("-created_at")

    @classmethod
    def get_without_context(
        cls,
        organization_id,
    ) -> QuerySet:
        return cls.base_queryset().filter(
            organization_id=organization_id,
            context_id__isnull=True,
        ).order_by("-created_at")

    @classmethod
    def get_by_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(checkout_id=checkout_id).first()

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            checkout__payment_link_id=payment_link_id,
        ).first()

    @classmethod
    def get_enabled(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(is_enabled=True).order_by("-created_at")

    @classmethod
    def get_disabled(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(is_enabled=False).order_by("-created_at")

    @classmethod
    def get_by_theme_mode(
        cls,
        theme_mode,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(theme_mode=theme_mode).order_by("-created_at")

    @classmethod
    def get_by_font_family(
        cls,
        font_family,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(font_family=font_family).order_by("-created_at")

    @classmethod
    def get_using_custom_theme(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        return cls.get_by_theme_mode(
            PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_branding(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            Q(show_brand_name=True) | Q(show_logo=True),
        ).order_by("-created_at")

    @classmethod
    def get_with_logo(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            show_logo=True,
            logo_url__gt="",
        ).order_by("-created_at")

    @classmethod
    def get_with_cover_image(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            show_cover_image=True,
            cover_image_url__gt="",
        ).order_by("-created_at")

    @classmethod
    def get_with_custom_css(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.exclude(custom_css_variables={}).order_by(
            "-created_at"
        )

    @classmethod
    def filter_customizations(
        cls,
        organization_id=None,
        context_id=None,
        checkout_id=None,
        payment_link_id=None,
        is_enabled=None,
        theme_mode=None,
        theme_modes=None,
        font_family=None,
        font_families=None,
        button_style=None,
        logo_position=None,
        content_width=None,
        show_brand_name=None,
        show_logo=None,
        show_cover_image=None,
        show_secure_payment_badge=None,
        show_powered_by=None,
        uses_custom_theme=None,
        has_logo=None,
        has_cover_image=None,
        created_after=None,
        created_before=None,
        updated_after=None,
        updated_before=None,
        search=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )

        if checkout_id is not None:
            queryset = queryset.filter(checkout_id=checkout_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                checkout__payment_link_id=payment_link_id,
            )

        if is_enabled is not None:
            queryset = queryset.filter(is_enabled=is_enabled)

        if theme_mode:
            queryset = queryset.filter(theme_mode=theme_mode)

        normalized_theme_modes = cls._normalize_values(theme_modes)
        if normalized_theme_modes:
            queryset = queryset.filter(theme_mode__in=normalized_theme_modes)

        if font_family:
            queryset = queryset.filter(font_family=font_family)

        normalized_font_families = cls._normalize_values(font_families)
        if normalized_font_families:
            queryset = queryset.filter(
                font_family__in=normalized_font_families,
            )

        if button_style:
            queryset = queryset.filter(button_style=button_style)

        if logo_position:
            queryset = queryset.filter(logo_position=logo_position)

        if content_width:
            queryset = queryset.filter(content_width=content_width)

        if show_brand_name is not None:
            queryset = queryset.filter(show_brand_name=show_brand_name)

        if show_logo is not None:
            queryset = queryset.filter(show_logo=show_logo)

        if show_cover_image is not None:
            queryset = queryset.filter(show_cover_image=show_cover_image)

        if show_secure_payment_badge is not None:
            queryset = queryset.filter(
                show_secure_payment_badge=show_secure_payment_badge,
            )

        if show_powered_by is not None:
            queryset = queryset.filter(show_powered_by=show_powered_by)

        if uses_custom_theme is not None:
            custom_theme = PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM
            if uses_custom_theme:
                queryset = queryset.filter(theme_mode=custom_theme)
            else:
                queryset = queryset.exclude(theme_mode=custom_theme)

        if has_logo is True:
            queryset = queryset.filter(
                show_logo=True,
                logo_url__gt="",
            )
        elif has_logo is False:
            queryset = queryset.filter(
                Q(show_logo=False) | Q(logo_url=""),
            )

        if has_cover_image is True:
            queryset = queryset.filter(
                show_cover_image=True,
                cover_image_url__gt="",
            )
        elif has_cover_image is False:
            queryset = queryset.filter(
                Q(show_cover_image=False) | Q(cover_image_url=""),
            )

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        if updated_after is not None:
            queryset = queryset.filter(updated_at__gte=updated_after)

        if updated_before is not None:
            queryset = queryset.filter(updated_at__lte=updated_before)

        if search:
            search = search.strip()
            if search:
                queryset = queryset.filter(
                    Q(brand_name__icontains=search)
                    | Q(logo_alt_text__icontains=search)
                    | Q(custom_footer_text__icontains=search)
                    | Q(checkout__payment_link__name__icontains=search)
                    | Q(checkout__payment_link__title__icontains=search)
                    | Q(checkout__payment_link__public_token__icontains=search)
                )

        return queryset.order_by("-created_at")

    @classmethod
    def get_recent(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ) -> QuerySet:
        limit = cls._normalize_limit(limit)
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

        if limit is not None:
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_recent_enabled(
        cls,
        organization_id=None,
        context_id=None,
        limit=20,
    ) -> QuerySet:
        limit = cls._normalize_limit(limit)
        queryset = cls.get_enabled(
            organization_id=organization_id,
            context_id=context_id,
        )

        if limit is not None:
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_recent_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        ).filter(checkout_id=checkout_id).order_by("-created_at")

        if limit is not None:
            queryset = queryset[:limit]

        return queryset.first()

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
        limit=20,
    ):
        limit = cls._normalize_limit(limit)
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            checkout__payment_link_id=payment_link_id,
        ).order_by("-created_at")

        if limit is not None:
            queryset = queryset[:limit]

        return queryset.first()

    @classmethod
    def get_with_custom_footer(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.exclude(custom_footer_text="").order_by("-created_at")

    @classmethod
    def get_with_secure_payment_badge(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            show_secure_payment_badge=True,
        ).order_by("-created_at")

    @classmethod
    def get_with_powered_by(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(show_powered_by=True).order_by("-created_at")

    @classmethod
    def get_available(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            is_enabled=True,
            checkout__is_enabled=True,
            checkout__payment_link__is_active=True,
            checkout__payment_link__status="ACTIVE",
        ).order_by("-created_at")

    @classmethod
    def get_unavailable(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            Q(is_enabled=False)
            | Q(checkout__is_enabled=False)
            | Q(checkout__payment_link__is_active=False)
            | ~Q(checkout__payment_link__status="ACTIVE")
        ).order_by("-created_at")

    @classmethod
    def get_created_between(
        cls,
        start,
        end,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        if start > end:
            raise ValueError("Start date must not be later than end date.")

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            created_at__gte=start,
            created_at__lte=end,
        ).order_by("-created_at")

    @classmethod
    def get_created_on_date(
        cls,
        target_date: date,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        if isinstance(target_date, datetime):
            target_date = target_date.date()

        if not isinstance(target_date, date):
            raise ValueError("Target date must be a date instance.")

        current_timezone = timezone.get_current_timezone()
        start = timezone.make_aware(
            datetime.combine(target_date, time.min),
            current_timezone,
        )
        end = start + timedelta(days=1)

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            created_at__gte=start,
            created_at__lt=end,
        ).order_by("-created_at")

    @classmethod
    def get_created_today(
        cls,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        return cls.get_created_on_date(
            timezone.localdate(),
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_checkout_ids(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        checkout_ids = cls._normalize_values(checkout_ids)
        if not checkout_ids:
            return cls.base_queryset().none()

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(checkout_id__in=checkout_ids).order_by(
            "-created_at"
        )

    @classmethod
    def get_for_payment_link_ids(
        cls,
        payment_link_ids,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        payment_link_ids = cls._normalize_values(payment_link_ids)
        if not payment_link_ids:
            return cls.base_queryset().none()

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            checkout__payment_link_id__in=payment_link_ids,
        ).order_by("-created_at")

    @classmethod
    def count_by_theme_mode(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return list(
            queryset.values("theme_mode")
            .annotate(total=Count("id"))
            .order_by("theme_mode")
        )

    @classmethod
    def count_by_font_family(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return list(
            queryset.values("font_family")
            .annotate(total=Count("id"))
            .order_by("font_family")
        )

    @classmethod
    def count_by_button_style(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return list(
            queryset.values("button_style")
            .annotate(total=Count("id"))
            .order_by("button_style")
        )

    @classmethod
    def count_by_logo_position(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return list(
            queryset.values("logo_position")
            .annotate(total=Count("id"))
            .order_by("logo_position")
        )

    @classmethod
    def count_by_content_width(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return list(
            queryset.values("content_width")
            .annotate(total=Count("id"))
            .order_by("content_width")
        )

    @classmethod
    def get_distinct_theme_modes(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.order_by().values_list(
            "theme_mode",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_font_families(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.order_by().values_list(
            "font_family",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_button_styles(
        cls,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.order_by().values_list(
            "button_style",
            flat=True,
        ).distinct()

    @classmethod
    def get_latest_for_checkouts(
        cls,
        checkout_ids,
        organization_id=None,
        context_id=None,
    ) -> QuerySet:
        checkout_ids = cls._normalize_values(checkout_ids)
        if not checkout_ids:
            return cls.base_queryset().none()

        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(checkout_id__in=checkout_ids).order_by(
            "checkout_id",
            "-created_at",
        ).distinct("checkout_id")

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        created_after=None,
        created_before=None,
        theme_modes=None,
        include_disabled=True,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        normalized_theme_modes = cls._normalize_values(theme_modes)
        if normalized_theme_modes:
            queryset = queryset.filter(theme_mode__in=normalized_theme_modes)

        if not include_disabled:
            queryset = queryset.filter(is_enabled=True)

        return queryset.order_by("-created_at")

    @classmethod
    def get_activity_summary(
        cls,
        organization_id,
        context_id=None,
        created_after=None,
        created_before=None,
    ):
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        summary = queryset.aggregate(
            total=Count("id"),
            enabled=Count("id", filter=Q(is_enabled=True)),
            disabled=Count("id", filter=Q(is_enabled=False)),
            custom_themes=Count(
                "id",
                filter=Q(theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM),
            ),
            with_logo=Count(
                "id",
                filter=Q(show_logo=True) & ~Q(logo_url=""),
            ),
            with_cover_image=Count(
                "id",
                filter=Q(show_cover_image=True) & ~Q(cover_image_url=""),
            ),
            unique_checkouts=Count("checkout_id", distinct=True),
            unique_payment_links=Count(
                "checkout__payment_link_id",
                distinct=True,
            ),
        )

        return {
            key: value or 0
            for key, value in summary.items()
        }

    @classmethod
    def get_queryset_for_enabled_review(
        cls,
        organization_id,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(is_enabled=True).order_by("-updated_at")

    @classmethod
    def get_queryset_for_custom_theme_review(
        cls,
        organization_id,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
        ).order_by("-updated_at")

    @classmethod
    def get_queryset_for_branding_review(
        cls,
        organization_id,
        context_id=None,
    ) -> QuerySet:
        queryset = cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.filter(
            Q(show_brand_name=True) | Q(show_logo=True),
        ).order_by("-updated_at")