Pythonfrom datetime import date, datetime

from django.db.models import Count, Q, QuerySet

from core.finance.payment_methods.models.alternative_payment_methods.ussd_payment_method import (
    USSDPaymentMethod,
)


class USSDPaymentMethodSelector:
    """
    Read-only query interface for USSD payment method details.

    The selector keeps USSD-specific filtering separate from the central
    PaymentMethod lifecycle and classification fields. Related central
    payment method data is loaded eagerly to avoid N+1 queries.
    """

    @staticmethod
    def get_queryset() -> QuerySet:
        """
        Return the optimized base queryset.

        The central payment method, its type, and its provider are loaded
        with each USSD record because they are commonly needed when
        displaying or filtering payment method information.
        """
        return (
            USSDPaymentMethod.objects.select_related(
                "payment_method",
                "payment_method__payment_method_type",
                "payment_method__provider",
            )
            .all()
        )

    @classmethod
    def get_by_id(cls, ussd_payment_method_id) -> USSDPaymentMethod | None:
        """Return a USSD payment method by its primary key."""
        return cls.get_queryset().filter(
            pk=ussd_payment_method_id,
        ).first()

    @classmethod
    def get_by_payment_method_id(
        cls,
        payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Return USSD details associated with a central payment method."""
        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        ).first()

    @classmethod
    def get_by_ussd_code(
        cls,
        ussd_code: str,
    ) -> QuerySet:
        """Return records matching an exact USSD access code."""
        if not ussd_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            ussd_code__iexact=ussd_code.strip(),
        )

    @classmethod
    def get_all(cls) -> QuerySet:
        """Return all USSD payment method records."""
        return cls.get_queryset()

    @classmethod
    def get_available(cls) -> QuerySet:
        """Return USSD channels currently marked as available."""
        return cls.get_queryset().filter(is_available=True)

    @classmethod
    def get_unavailable(cls) -> QuerySet:
        """Return USSD channels currently marked as unavailable."""
        return cls.get_queryset().filter(is_available=False)

    @classmethod
    def filter_by_provider_type(
        cls,
        provider_type: str,
    ) -> QuerySet:
        """Filter USSD channels by provider category."""
        if not provider_type:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_type=provider_type.strip().upper(),
        )

    @classmethod
    def filter_by_provider_name(
        cls,
        provider_name: str,
        exact: bool = False,
    ) -> QuerySet:
        """Filter USSD channels by their configured provider display name."""
        if not provider_name:
            return cls.get_queryset().none()

        lookup = "provider_name__iexact" if exact else "provider_name__icontains"

        return cls.get_queryset().filter(
            **{lookup: provider_name.strip()},
        )

    @classmethod
    def filter_by_channel_type(
        cls,
        channel_type: str,
    ) -> QuerySet:
        """Filter USSD channels by the financial service they provide."""
        if not channel_type:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            channel_type=channel_type.strip().upper(),
        )

    @classmethod
    def filter_by_channel_name(
        cls,
        channel_name: str,
        exact: bool = False,
    ) -> QuerySet:
        """Filter USSD channels by their configured channel name."""
        if not channel_name:
            return cls.get_queryset().none()

        lookup = "channel_name__iexact" if exact else "channel_name__icontains"

        return cls.get_queryset().filter(
            **{lookup: channel_name.strip()},
        )

    @classmethod
    def filter_by_country_code(
        cls,
        country_code: str,
    ) -> QuerySet:
        """Filter USSD channels by ISO alpha-2 country code."""
        if not country_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            country_code=country_code.strip().upper(),
        )

    @classmethod
    def filter_by_currency(
        cls,
        currency: str,
    ) -> QuerySet:
        """Filter USSD channels by ISO 4217 currency code."""
        if not currency:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            currency=currency.strip().upper(),
        )

    @classmethod
    def filter_by_country_and_currency(
        cls,
        country_code: str | None = None,
        currency: str | None = None,
    ) -> QuerySet:
        """Filter by country, currency, or their combination."""
        queryset = cls.get_queryset()

        if country_code:
            queryset = queryset.filter(
                country_code=country_code.strip().upper(),
            )

        if currency:
            queryset = queryset.filter(
                currency=currency.strip().upper(),
            )

        return queryset

    @classmethod
    def filter_by_mobile_number_requirement(
        cls,
        required: bool = True,
    ) -> QuerySet:
        """Filter by whether access requires a mobile number."""
        return cls.get_queryset().filter(
            requires_mobile_number=required,
        )

    @classmethod
    def requiring_mobile_number(cls) -> QuerySet:
        """Return channels that require a mobile number."""
        return cls.filter_by_mobile_number_requirement(True)

    @classmethod
    def not_requiring_mobile_number(cls) -> QuerySet:
        """Return channels that do not require a mobile number."""
        return cls.filter_by_mobile_number_requirement(False)

    @classmethod
    def filter_by_smartphone_support(
        cls,
        supported: bool = True,
    ) -> QuerySet:
        """Filter channels by smartphone compatibility."""
        return cls.get_queryset().filter(
            supports_smartphone=supported,
        )

    @classmethod
    def filter_by_feature_phone_support(
        cls,
        supported: bool = True,
    ) -> QuerySet:
        """Filter channels by feature phone compatibility."""
        return cls.get_queryset().filter(
            supports_feature_phone=supported,
        )

    @classmethod
    def get_smartphone_supported(cls) -> QuerySet:
        """Return channels accessible from smartphones."""
        return cls.filter_by_smartphone_support(True)

    @classmethod
    def get_feature_phone_supported(cls) -> QuerySet:
        """Return channels accessible from feature phones."""
        return cls.filter_by_feature_phone_support(True)

    @classmethod
    def get_mobile_device_supported(cls) -> QuerySet:
        """Return channels accessible from at least one phone category."""
        return cls.get_queryset().filter(
            Q(supports_smartphone=True)
            | Q(supports_feature_phone=True)
        )

    @classmethod
    def get_without_mobile_device_support(cls) -> QuerySet:
        """Return channels that support neither smartphone nor feature phone."""
        return cls.get_queryset().filter(
            supports_smartphone=False,
            supports_feature_phone=False,
        )

    @classmethod
    def filter_by_instructions(
        cls,
        has_instructions: bool = True,
    ) -> QuerySet:
        """Filter channels according to whether instructions are configured."""
        queryset = cls.get_queryset()

        if has_instructions:
            return queryset.exclude(instructions="")

        return queryset.filter(instructions="")

    @classmethod
    def get_with_instructions(cls) -> QuerySet:
        """Return channels with customer-facing instructions."""
        return cls.filter_by_instructions(True)

    @classmethod
    def get_without_instructions(cls) -> QuerySet:
        """Return channels without customer-facing instructions."""
        return cls.filter_by_instructions(False)

    @classmethod
    def filter_by_payment_method_status(
        cls,
        status: str,
    ) -> QuerySet:
        """Filter using the lifecycle status of the central payment method."""
        if not status:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__status=status.strip().upper(),
        )

    @classmethod
    def filter_by_payment_method_type(
        cls,
        payment_method_type_id,
    ) -> QuerySet:
        """Filter by the central payment method type."""
        if not payment_method_type_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id=payment_method_type_id,
        )

    @classmethod
    def filter_by_provider_id(
        cls,
        provider_id,
    ) -> QuerySet:
        """Filter by the provider associated with the central payment method."""
        if not provider_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__provider_id=provider_id,
        )

    @classmethod
    def filter_by_payment_method_active_status(
        cls,
        is_active: bool = True,
    ) -> QuerySet:
        """Filter by the central payment method active flag."""
        return cls.get_queryset().filter(
            payment_method__is_active=is_active,
        )

    @classmethod
    def filter_by_payment_method_verification_status(
        cls,
        verification_status: str,
    ) -> QuerySet:
        """Filter by central payment method verification status."""
        if not verification_status:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__verification_status=verification_status.strip().upper(),
        )

    @classmethod
    def filter_by_payment_method_verified(
        cls,
        is_verified: bool = True,
    ) -> QuerySet:
        """Filter by the central payment method verification flag."""
        return cls.get_queryset().filter(
            payment_method__is_verified=is_verified,
        )

    @classmethod
    def filter_by_payment_method_reusable(
        cls,
        is_reusable: bool = True,
    ) -> QuerySet:
        """Filter by whether the central payment method is reusable."""
        return cls.get_queryset().filter(
            payment_method__is_reusable=is_reusable,
        )

    @classmethod
    def filter_by_payment_method(
        cls,
        payment_method_id=None,
        status: str | None = None,
        payment_method_type_id=None,
        provider_id=None,
        is_active: bool | None = None,
        is_verified: bool | None = None,
        verification_status: str | None = None,
        is_reusable: bool | None = None,
    ) -> QuerySet:
        """Apply multiple central payment method filters."""
        queryset = cls.get_queryset()

        if payment_method_id:
            queryset = queryset.filter(
                payment_method_id=payment_method_id,
            )

        if status:
            queryset = queryset.filter(
                payment_method__status=status.strip().upper(),
            )

        if payment_method_type_id:
            queryset = queryset.filter(
                payment_method__payment_method_type_id=payment_method_type_id,
            )

        if provider_id:
            queryset = queryset.filter(
                payment_method__provider_id=provider_id,
            )

        if is_active is not None:
            queryset = queryset.filter(
                payment_method__is_active=is_active,
            )

        if is_verified is not None:
            queryset = queryset.filter(
                payment_method__is_verified=is_verified,
            )

        if verification_status:
            queryset = queryset.filter(
                payment_method__verification_status=verification_status.strip().upper(),
            )

        if is_reusable is not None:
            queryset = queryset.filter(
                payment_method__is_reusable=is_reusable,
            )

        return queryset

    @classmethod
    def filter_channels(
        cls,
        provider_type: str | None = None,
        provider_name: str | None = None,
        channel_type: str | None = None,
        channel_name: str | None = None,
        ussd_code: str | None = None,
        country_code: str | None = None,
        currency: str | None = None,
        is_available: bool | None = None,
        requires_mobile_number: bool | None = None,
        supports_smartphone: bool | None = None,
        supports_feature_phone: bool | None = None,
    ) -> QuerySet:
        """Apply a combination of USSD-specific filters."""
        queryset = cls.get_queryset()

        if provider_type:
            queryset = queryset.filter(
                provider_type=provider_type.strip().upper(),
            )

        if provider_name:
            queryset = queryset.filter(
                provider_name__icontains=provider_name.strip(),
            )

        if channel_type:
            queryset = queryset.filter(
                channel_type=channel_type.strip().upper(),
            )

        if channel_name:
            queryset = queryset.filter(
                channel_name__icontains=channel_name.strip(),
            )

        if ussd_code:
            queryset = queryset.filter(
                ussd_code__iexact=ussd_code.strip(),
            )

        if country_code:
            queryset = queryset.filter(
                country_code=country_code.strip().upper(),
            )

        if currency:
            queryset = queryset.filter(
                currency=currency.strip().upper(),
            )

        if is_available is not None:
            queryset = queryset.filter(
                is_available=is_available,
            )

        if requires_mobile_number is not None:
            queryset = queryset.filter(
                requires_mobile_number=requires_mobile_number,
            )

        if supports_smartphone is not None:
            queryset = queryset.filter(
                supports_smartphone=supports_smartphone,
            )

        if supports_feature_phone is not None:
            queryset = queryset.filter(
                supports_feature_phone=supports_feature_phone,
            )

        return queryset

    @classmethod
    def search(
        cls,
        query: str,
        include_payment_method_fields: bool = True,
    ) -> QuerySet:
        """
        Search non-sensitive USSD and related payment method display fields.

        The search deliberately excludes metadata and authentication-related
        values. USSD codes are public access identifiers and may be searched.
        """
        if not query or not query.strip():
            return cls.get_queryset().none()

        query = query.strip()

        search_filter = (
            Q(provider_name__icontains=query)
            | Q(channel_name__icontains=query)
            | Q(ussd_code__icontains=query)
            | Q(country_code__icontains=query)
            | Q(currency__icontains=query)
            | Q(instructions__icontains=query)
        )

        if include_payment_method_fields:
            search_filter |= (
                Q(payment_method__display_name__icontains=query)
                | Q(payment_method__nickname__icontains=query)
                | Q(payment_method__masked_identifier__icontains=query)
            )

        return cls.get_queryset().filter(search_filter).distinct()

    @classmethod
    def search_by_provider_or_channel(
        cls,
        query: str,
    ) -> QuerySet:
        """Search provider and channel display names."""
        if not query or not query.strip():
            return cls.get_queryset().none()

        query = query.strip()

        return cls.get_queryset().filter(
            Q(provider_name__icontains=query)
            | Q(channel_name__icontains=query)
        ).distinct()

    @classmethod
    def search_by_ussd_code(
        cls,
        query: str,
    ) -> QuerySet:
        """Search public USSD access codes."""
        if not query or not query.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            ussd_code__icontains=query.strip(),
        )

    @classmethod
    def filter_by_metadata_key(
        cls,
        key: str,
    ) -> QuerySet:
        """Return records whose metadata contains the specified key."""
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            metadata__has_key=key,
        )

    @classmethod
    def filter_by_metadata_value(
        cls,
        key: str,
        value,
    ) -> QuerySet:
        """Filter records by an exact metadata key and value."""
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__{key}": value},
        )

    @classmethod
    def filter_by_metadata(
        cls,
        metadata: dict,
    ) -> QuerySet:
        """Filter records whose metadata contains the supplied mapping."""
        if not isinstance(metadata, dict) or not metadata:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            metadata__contains=metadata,
        )

    @classmethod
    def filter_created_between(
        cls,
        start_date: date | datetime,
        end_date: date | datetime,
    ) -> QuerySet:
        """Return records created within an inclusive date range."""
        if not start_date or not end_date or start_date > end_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__range=(start_date, end_date),
        )

    @classmethod
    def filter_updated_between(
        cls,
        start_date: date | datetime,
        end_date: date | datetime,
    ) -> QuerySet:
        """Return records updated within an inclusive date range."""
        if not start_date or not end_date or start_date > end_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__range=(start_date, end_date),
        )

    @classmethod
    def get_created_after(
        cls,
        start_date: date | datetime,
    ) -> QuerySet:
        """Return records created at or after the supplied date."""
        if not start_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__gte=start_date,
        )

    @classmethod
    def get_created_before(
        cls,
        end_date: date | datetime,
    ) -> QuerySet:
        """Return records created at or before the supplied date."""
        if not end_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__lte=end_date,
        )

    @classmethod
    def get_updated_after(
        cls,
        start_date: date | datetime,
    ) -> QuerySet:
        """Return records updated at or after the supplied date."""
        if not start_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__gte=start_date,
        )

    @classmethod
    def get_updated_before(
        cls,
        end_date: date | datetime,
    ) -> QuerySet:
        """Return records updated at or before the supplied date."""
        if not end_date:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__lte=end_date,
        )

    @classmethod
    def get_recently_created(
        cls,
        limit: int | None = None,
    ) -> QuerySet:
        """Return the most recently created USSD channels."""
        queryset = cls.get_queryset().order_by("-created_at")

        if limit is not None:
            queryset = queryset[:max(0, limit)]

        return queryset

    @classmethod
    def get_recently_updated(
        cls,
        limit: int | None = None,
    ) -> QuerySet:
        """Return the most recently updated USSD channels."""
        queryset = cls.get_queryset().order_by("-updated_at")

        if limit is not None:
            queryset = queryset[:max(0, limit)]

        return queryset

    @classmethod
    def order_by_created_at(
        cls,
        descending: bool = True,
    ) -> QuerySet:
        """Order records by creation timestamp."""
        ordering = "-created_at" if descending else "created_at"

        return cls.get_queryset().order_by(ordering)

    @classmethod
    def order_by_updated_at(
        cls,
        descending: bool = True,
    ) -> QuerySet:
        """Order records by last update timestamp."""
        ordering = "-updated_at" if descending else "updated_at"

        return cls.get_queryset().order_by(ordering)

    @classmethod
    def order_by_provider_name(
        cls,
        descending: bool = False,
    ) -> QuerySet:
        """Order records alphabetically by provider name."""
        ordering = "-provider_name" if descending else "provider_name"

        return cls.get_queryset().order_by(ordering, "-created_at")

    @classmethod
    def order_by_channel_name(
        cls,
        descending: bool = False,
    ) -> QuerySet:
        """Order records alphabetically by channel name."""
        ordering = "-channel_name" if descending else "channel_name"

        return cls.get_queryset().order_by(ordering, "-created_at")

    @classmethod
    def get_distinct_provider_types(cls) -> QuerySet:
        """Return distinct provider type values."""
        return (
            cls.get_queryset()
            .order_by()
            .values_list("provider_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_channel_types(cls) -> QuerySet:
        """Return distinct channel type values."""
        return (
            cls.get_queryset()
            .order_by()
            .values_list("channel_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_provider_names(cls) -> QuerySet:
        """Return distinct non-empty provider names."""
        return (
            cls.get_queryset()
            .exclude(provider_name="")
            .order_by()
            .values_list("provider_name", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_channel_names(cls) -> QuerySet:
        """Return distinct non-empty channel names."""
        return (
            cls.get_queryset()
            .exclude(channel_name="")
            .order_by()
            .values_list("channel_name", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_country_codes(cls) -> QuerySet:
        """Return distinct non-empty country codes."""
        return (
            cls.get_queryset()
            .exclude(country_code="")
            .order_by()
            .values_list("country_code", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_currencies(cls) -> QuerySet:
        """Return distinct non-empty currency codes."""
        return (
            cls.get_queryset()
            .exclude(currency="")
            .order_by()
            .values_list("currency", flat=True)
            .distinct()
        )

    @classmethod
    def get_provider_type_counts(cls) -> QuerySet:
        """Return the number of records grouped by provider type."""
        return (
            cls.get_queryset()
            .order_by()
            .values("provider_type")
            .annotate(total=Count("id"))
            .order_by("provider_type")
        )

    @classmethod
    def get_channel_type_counts(cls) -> QuerySet:
        """Return the number of records grouped by channel type."""
        return (
            cls.get_queryset()
            .order_by()
            .values("channel_type")
            .annotate(total=Count("id"))
            .order_by("channel_type")
        )

    @classmethod
    def get_country_counts(cls) -> QuerySet:
        """Return the number of records grouped by country code."""
        return (
            cls.get_queryset()
            .exclude(country_code="")
            .order_by()
            .values("country_code")
            .annotate(total=Count("id"))
            .order_by("country_code")
        )

    @classmethod
    def get_currency_counts(cls) -> QuerySet:
        """Return the number of records grouped by currency."""
        return (
            cls.get_queryset()
            .exclude(currency="")
            .order_by()
            .values("currency")
            .annotate(total=Count("id"))
            .order_by("currency")
        )

    @classmethod
    def count_all(cls) -> int:
        """Return the total number of USSD payment method records."""
        return cls.get_queryset().count()

    @classmethod
    def count_available(cls) -> int:
        """Return the number of available USSD channels."""
        return cls.get_available().count()

    @classmethod
    def count_unavailable(cls) -> int:
        """Return the number of unavailable USSD channels."""
        return cls.get_unavailable().count()

    @classmethod
    def count_by_provider_type(
        cls,
        provider_type: str,
    ) -> int:
        """Count USSD channels for a provider category."""
        return cls.filter_by_provider_type(provider_type).count()

    @classmethod
    def count_by_channel_type(
        cls,
        channel_type: str,
    ) -> int:
        """Count USSD channels for a channel category."""
        return cls.filter_by_channel_type(channel_type).count()

    @classmethod
    def count_by_country_code(
        cls,
        country_code: str,
    ) -> int:
        """Count USSD channels registered for a country."""
        return cls.filter_by_country_code(country_code).count()

    @classmethod
    def count_by_currency(
        cls,
        currency: str,
    ) -> int:
        """Count USSD channels supporting a currency."""
        return cls.filter_by_currency(currency).count()

    @classmethod
    def count_requiring_mobile_number(cls) -> int:
        """Count channels that require a mobile number."""
        return cls.requiring_mobile_number().count()

    @classmethod
    def count_supporting_smartphones(cls) -> int:
        """Count channels supporting smartphones."""
        return cls.get_smartphone_supported().count()

    @classmethod
    def count_supporting_feature_phones(cls) -> int:
        """Count channels supporting feature phones."""
        return cls.get_feature_phone_supported().count()

    @classmethod
    def count_mobile_device_supported(cls) -> int:
        """Count channels supporting at least one mobile device category."""
        return cls.get_mobile_device_supported().count()

    @classmethod
    def get_available_by_provider_type(
        cls,
        provider_type: str,
    ) -> QuerySet:
        """Return available channels for a provider category."""
        if not provider_type:
            return cls.get_queryset().none()

        return cls.get_available().filter(
            provider_type=provider_type.strip().upper(),
        )

    @classmethod
    def get_available_by_channel_type(
        cls,
        channel_type: str,
    ) -> QuerySet:
        """Return available channels for a channel category."""
        if not channel_type:
            return cls.get_queryset().none()

        return cls.get_available().filter(
            channel_type=channel_type.strip().upper(),
        )

    @classmethod
    def get_available_for_country(
        cls,
        country_code: str,
        currency: str | None = None,
    ) -> QuerySet:
        """Return available channels for a country and optional currency."""
        if not country_code:
            return cls.get_queryset().none()

        queryset = cls.get_available().filter(
            country_code=country_code.strip().upper(),
        )

        if currency:
            queryset = queryset.filter(
                currency=currency.strip().upper(),
            )

        return queryset

    @classmethod
    def get_available_for_device(
        cls,
        smartphone: bool = False,
        feature_phone: bool = False,
    ) -> QuerySet:
        """
        Return available channels supported by the requested device category.

        At least one device category must be requested. When both are true,
        channels supporting either category are returned.
        """
        if not smartphone and not feature_phone:
            return cls.get_queryset().none()

        device_filter = Q()

        if smartphone:
            device_filter |= Q(supports_smartphone=True)

        if feature_phone:
            device_filter |= Q(supports_feature_phone=True)

        return cls.get_available().filter(device_filter).distinct()

    @classmethod
    def get_available_for_payment_method(
        cls,
        payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Return available USSD details for a central payment method."""
        if not payment_method_id:
            return None

        return cls.get_available().filter(
            payment_method_id=payment_method_id,
        ).first()

    @classmethod
    def get_for_provider_and_channel(
        cls,
        provider_type: str,
        channel_type: str,
    ) -> QuerySet:
        """Return channels matching both provider and channel categories."""
        if not provider_type or not channel_type:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_type=provider_type.strip().upper(),
            channel_type=channel_type.strip().upper(),
        )

    @classmethod
    def get_available_for_provider_and_channel(
        cls,
        provider_type: str,
        channel_type: str,
    ) -> QuerySet:
        """Return available channels matching both categories."""
        if not provider_type or not channel_type:
            return cls.get_queryset().none()

        return cls.get_available().filter(
            provider_type=provider_type.strip().upper(),
            channel_type=channel_type.strip().upper(),
        )

    @classmethod
    def get_for_payment_method_ids(
        cls,
        payment_method_ids,
    ) -> QuerySet:
        """Return USSD details associated with a collection of payment IDs."""
        if not payment_method_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id__in=payment_method_ids,
        ).distinct()

    @classmethod
    def get_with_metadata(cls) -> QuerySet:
        """Return records with non-empty metadata."""
        return cls.get_queryset().exclude(metadata={})

    @classmethod
    def get_without_metadata(cls) -> QuerySet:
        """Return records with empty metadata."""
        return cls.get_queryset().filter(metadata={})

    @classmethod
    def get_available_with_mobile_number_requirement(cls) -> QuerySet:
        """Return available channels that require a mobile number."""
        return cls.get_available().filter(
            requires_mobile_number=True,
        )

    @classmethod
    def get_available_without_mobile_number_requirement(cls) -> QuerySet:
        """Return available channels that do not require a mobile number."""
        return cls.get_available().filter(
            requires_mobile_number=False,
        )

    @classmethod
    def get_available_with_instructions(cls) -> QuerySet:
        """Return available channels with customer-facing instructions."""
        return cls.get_available().exclude(instructions="")

    @classmethod
    def get_queryset_for_display(cls) -> QuerySet:
        """
        Return available channels in their default display order.

        The related central payment method and its provider/type are
        selected eagerly for display consumers.
        """
        return cls.get_available().order_by(
            "provider_name",
            "channel_name",
            "-created_at",
        )