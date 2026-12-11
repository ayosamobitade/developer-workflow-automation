from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)
from core.finance.payment_links.services.usage.payment_link_usage_service import (
    PaymentLinkUsageService,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkUsageServiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.payment_link = PaymentLinkFactory.create()

    def create_usage(self, *, payment_link=None, **overrides):
        link = payment_link or self.payment_link

        data = {
            "scope": PaymentLinkUsage.Scope.GLOBAL,
            "scope_reference": "",
            "status": PaymentLinkUsage.Status.ACTIVE,
            "currency": "NGN",
            "usage_count": 0,
            "used_quantity": 0,
            "used_amount": Decimal("0.00"),
            "usage_limit": None,
            "quantity_limit": None,
            "amount_limit": None,
            "period_start": None,
            "period_end": None,
            "first_used_at": None,
            "last_used_at": None,
            "exhausted_at": None,
            "metadata": {},
        }
        data.update(overrides)

        return PaymentLinkUsageService.create(
            payment_link_id=link.pk,
            currency=data.pop("currency"),
            **data,
        )

    def test_get_queryset_returns_usage_queryset(self):
        usage = self.create_usage()

        queryset = PaymentLinkUsageService.get_queryset()

        self.assertIsInstance(queryset, type(PaymentLinkUsage.objects.all()))
        self.assertTrue(queryset.filter(pk=usage.pk).exists())

    def test_get_queryset_can_disable_select_related(self):
        queryset = PaymentLinkUsageService.get_queryset(
            select_related=False,
        )

        self.assertIsNone(queryset.query.select_related)

    def test_get_by_id_returns_record(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_by_id(usage.pk)

        self.assertEqual(result, usage)

    def test_get_by_id_returns_none_for_missing_record(self):
        result = PaymentLinkUsageService.get_by_id(
            "00000000-0000-0000-0000-000000000001",
        )

        self.assertIsNone(result)

    def test_get_by_id_accepts_string_uuid(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_by_id(str(usage.pk))

        self.assertEqual(result.pk, usage.pk)

    def test_get_by_id_or_raise_returns_record(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_by_id_or_raise(usage.pk)

        self.assertEqual(result, usage)

    def test_get_by_id_or_raise_raises_for_missing_record(self):
        with self.assertRaises(PaymentLinkUsage.DoesNotExist):
            PaymentLinkUsageService.get_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001",
            )

    def test_get_records_returns_matching_records(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertIn(usage.pk, result.values_list("pk", flat=True))

    def test_get_active_records_returns_only_active_records(self):
        active = self.create_usage()
        self.create_usage(status=PaymentLinkUsage.Status.INACTIVE)

        result = PaymentLinkUsageService.get_active_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {active.pk},
        )

    def test_get_exhausted_records_returns_only_exhausted_records(self):
        exhausted_at = timezone.now()
        exhausted = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            usage_limit=1,
            exhausted_at=exhausted_at,
        )
        self.create_usage()

        result = PaymentLinkUsageService.get_exhausted_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {exhausted.pk},
        )

    def test_get_inactive_records_returns_only_inactive_records(self):
        inactive = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )
        self.create_usage()

        result = PaymentLinkUsageService.get_inactive_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {inactive.pk},
        )

    def test_get_records_for_scope_filters_scope(self):
        global_record = self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-001",
        )

        result = PaymentLinkUsageService.get_records_for_scope(
            PaymentLinkUsage.Scope.GLOBAL,
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {global_record.pk},
        )

    def test_get_global_records_returns_global_records(self):
        global_record = self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-002",
        )

        result = PaymentLinkUsageService.get_global_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {global_record.pk},
        )

    def test_get_customer_records_filters_scope_reference(self):
        matching = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-123",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-456",
        )

        result = PaymentLinkUsageService.get_customer_records(
            "customer-123",
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {matching.pk},
        )

    def test_get_customer_records_without_reference_returns_empty_queryset(self):
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-123",
        )

        result = PaymentLinkUsageService.get_customer_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertFalse(result.exists())

    def test_get_beneficiary_records_filters_scope_reference(self):
        matching = self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="beneficiary-123",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="beneficiary-456",
        )

        result = PaymentLinkUsageService.get_beneficiary_records(
            "beneficiary-123",
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {matching.pk},
        )

    def test_get_beneficiary_records_without_reference_returns_empty_queryset(self):
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="beneficiary-123",
        )

        result = PaymentLinkUsageService.get_beneficiary_records(
            payment_link_id=self.payment_link.pk,
        )

        self.assertFalse(result.exists())

    def test_get_records_for_organization_filters_organization(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_records_for_organization(
            usage.organization_id,
        )

        self.assertIn(usage.pk, result.values_list("pk", flat=True))

    def test_get_records_for_context_filters_context(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_records_for_context(
            usage.context_id,
        )

        self.assertIn(usage.pk, result.values_list("pk", flat=True))

    def test_get_records_with_limits_returns_limited_records(self):
        limited = self.create_usage(usage_limit=10)
        self.create_usage()

        result = PaymentLinkUsageService.get_records_with_limits(
            payment_link_id=self.payment_link.pk,
        )

        self.assertIn(limited.pk, result.values_list("pk", flat=True))
        self.assertEqual(result.count(), 1)

    def test_get_records_without_limits_returns_unlimited_records(self):
        unlimited = self.create_usage()
        self.create_usage(usage_limit=10)

        result = PaymentLinkUsageService.get_records_without_limits(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {unlimited.pk},
        )

    def test_get_records_with_usage_returns_records_with_consumption(self):
        used_at = timezone.now()
        used = self.create_usage(
            usage_count=1,
            used_quantity=2,
            used_amount=Decimal("25.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )
        self.create_usage()

        result = PaymentLinkUsageService.get_records_with_usage(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {used.pk},
        )

    def test_get_records_without_usage_returns_unused_records(self):
        unused = self.create_usage()
        used_at = timezone.now()
        self.create_usage(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("10.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        result = PaymentLinkUsageService.get_records_without_usage(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {unused.pk},
        )

    def test_get_records_within_period_returns_current_records(self):
        now = timezone.now()
        matching = self.create_usage(
            period_start=now - timedelta(days=1),
            period_end=now + timedelta(days=1),
        )
        self.create_usage(
            period_start=now - timedelta(days=3),
            period_end=now - timedelta(days=2),
        )

        result = PaymentLinkUsageService.get_records_within_period(
            at=now,
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {matching.pk},
        )

    def test_get_records_outside_period_returns_expired_or_future_records(self):
        now = timezone.now()
        expired = self.create_usage(
            period_start=now - timedelta(days=3),
            period_end=now - timedelta(days=2),
        )
        future = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="future-customer",
            period_start=now + timedelta(days=1),
            period_end=now + timedelta(days=2),
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="current-customer",
            period_start=now - timedelta(days=1),
            period_end=now + timedelta(days=1),
        )

        result = PaymentLinkUsageService.get_records_outside_period(
            at=now,
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {expired.pk, future.pk},
        )

    def test_get_records_reaching_any_limit_returns_limited_records(self):
        reached = self.create_usage(
            usage_count=2,
            usage_limit=2,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )
        self.create_usage(usage_limit=5)

        result = PaymentLinkUsageService.get_records_reaching_any_limit(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {reached.pk},
        )

    def test_get_records_not_reaching_any_limit_returns_unreached_records(self):
        unreached = self.create_usage(
            usage_count=1,
            usage_limit=5,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )
        self.create_usage(
            usage_count=2,
            usage_limit=2,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        result = PaymentLinkUsageService.get_records_not_reaching_any_limit(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {unreached.pk},
        )

    def test_get_records_for_currency_normalizes_currency(self):
        ngn_record = self.create_usage(currency="NGN")
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="usd-customer",
            currency="USD",
        )

        result = PaymentLinkUsageService.get_records_for_currency(
            "ngn",
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {ngn_record.pk},
        )

    def test_get_recent_records_returns_recently_updated_records(self):
        recent = self.create_usage()
        old = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="old-customer",
        )
        PaymentLinkUsage.objects.filter(pk=old.pk).update(
            updated_at=timezone.now() - timedelta(days=60),
        )

        result = PaymentLinkUsageService.get_recent_records(
            days=30,
            payment_link_id=self.payment_link.pk,
        )

        self.assertIn(recent.pk, result.values_list("pk", flat=True))
        self.assertNotIn(old.pk, result.values_list("pk", flat=True))

    def test_get_count_returns_total_matching_records(self):
        self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="count-customer",
        )

        result = PaymentLinkUsageService.get_count(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(result, 2)

    def test_get_count_supports_organization_context_scope_and_status_filters(self):
        usage = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="filtered-customer",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="filtered-beneficiary",
        )

        result = PaymentLinkUsageService.get_count(
            payment_link_id=self.payment_link.pk,
            organization_id=usage.organization_id,
            context_id=usage.context_id,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            status=PaymentLinkUsage.Status.ACTIVE,
        )

        self.assertEqual(result, 1)

    def test_get_totals_returns_aggregate_usage_values(self):
        used_at = timezone.now()
        self.create_usage(
            usage_count=2,
            used_quantity=3,
            used_amount=Decimal("20.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="totals-customer",
            usage_count=1,
            used_quantity=4,
            used_amount=Decimal("30.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        totals = PaymentLinkUsageService.get_totals(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(totals["usage_count"], 3)
        self.assertEqual(totals["used_quantity"], 7)
        self.assertEqual(totals["used_amount"], Decimal("50.00"))

    def test_get_status_counts_returns_counts_by_status(self):
        self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="status-customer",
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        counts = PaymentLinkUsageService.get_status_counts(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            counts[PaymentLinkUsage.Status.ACTIVE],
            1,
        )
        self.assertEqual(
            counts[PaymentLinkUsage.Status.INACTIVE],
            1,
        )

    def test_get_scope_counts_returns_counts_by_scope(self):
        self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="scope-customer",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="scope-beneficiary",
        )

        counts = PaymentLinkUsageService.get_scope_counts(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(counts[PaymentLinkUsage.Scope.GLOBAL], 1)
        self.assertEqual(counts[PaymentLinkUsage.Scope.CUSTOMER], 1)
        self.assertEqual(counts[PaymentLinkUsage.Scope.BENEFICIARY], 1)

    def test_exists_returns_true_for_matching_record(self):
        usage = self.create_usage()

        self.assertTrue(
            PaymentLinkUsageService.exists(usage_id=usage.pk),
        )

    def test_exists_returns_false_for_non_matching_record(self):
        self.create_usage()

        self.assertFalse(
            PaymentLinkUsageService.exists(
                usage_id="00000000-0000-0000-0000-000000000001",
            ),
        )

    def test_exists_supports_combined_filters(self):
        usage = self.create_usage()

        self.assertTrue(
            PaymentLinkUsageService.exists(
                usage_id=usage.pk,
                payment_link_id=self.payment_link.pk,
                organization_id=usage.organization_id,
                scope=usage.scope,
                scope_reference=usage.scope_reference,
                status=usage.status,
            ),
        )

    def test_get_choices_returns_scope_and_status_choices(self):
        choices = PaymentLinkUsageService.get_choices()

        self.assertIsInstance(choices, dict)
        self.assertIn("scope", choices)
        self.assertIn("status", choices)

    def test_get_records_by_status_filters_status(self):
        active = self.create_usage()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="inactive-by-status",
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        result = PaymentLinkUsageService.get_records_by_status(
            PaymentLinkUsage.Status.ACTIVE,
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {active.pk},
        )

    def test_get_records_by_scope_filters_scope(self):
        customer = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="by-scope-customer",
        )
        self.create_usage()

        result = PaymentLinkUsageService.get_records_by_scope(
            PaymentLinkUsage.Scope.CUSTOMER,
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {customer.pk},
        )

    def test_get_records_for_payment_link_filters_link(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_records_for_payment_link(
            self.payment_link.pk,
        )

        self.assertIn(usage.pk, result.values_list("pk", flat=True))

    def test_get_records_for_organization_and_link_filters_both(self):
        usage = self.create_usage()

        result = PaymentLinkUsageService.get_records_for_organization_and_link(
            usage.organization_id,
            self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {usage.pk},
        )

    def test_get_records_by_scope_reference_filters_reference(self):
        matching = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="reference-123",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="reference-456",
        )

        result = PaymentLinkUsageService.get_records_by_scope_reference(
            "reference-123",
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {matching.pk},
        )

    def test_get_records_by_scope_reference_can_filter_scope(self):
        customer = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="shared-reference",
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="shared-reference",
        )

        result = PaymentLinkUsageService.get_records_by_scope_reference(
            "shared-reference",
            scope=PaymentLinkUsage.Scope.CUSTOMER,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {customer.pk},
        )

    def test_get_records_with_exhaustion_timestamp_returns_exhausted_records(self):
        exhausted_at = timezone.now()
        exhausted = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )
        self.create_usage()

        result = PaymentLinkUsageService.get_records_with_exhaustion_timestamp(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {exhausted.pk},
        )

    def test_get_records_never_used_returns_unused_records(self):
        unused = self.create_usage()
        used_at = timezone.now()
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="used-customer",
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("1.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        result = PaymentLinkUsageService.get_records_never_used(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {unused.pk},
        )

    def test_get_records_within_usage_window_returns_overlapping_periods(self):
        now = timezone.now()
        matching = self.create_usage(
            period_start=now - timedelta(days=2),
            period_end=now + timedelta(days=2),
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="outside-window-customer",
            period_start=now - timedelta(days=5),
            period_end=now - timedelta(days=3),
        )

        result = PaymentLinkUsageService.get_records_within_usage_window(
            start=now - timedelta(days=1),
            end=now + timedelta(days=1),
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(
            set(result.values_list("pk", flat=True)),
            {matching.pk},
        )

    def test_get_records_within_usage_window_rejects_invalid_window(self):
        now = timezone.now()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.get_records_within_usage_window(
                start=now,
                end=now,
            )

    def test_get_amount_by_currency_aggregates_usage_amounts(self):
        self.create_usage(
            used_amount=Decimal("15.00"),
        )
        self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="usd-amount-customer",
            currency="USD",
            used_amount=Decimal("25.00"),
        )

        totals = PaymentLinkUsageService.get_amount_by_currency(
            payment_link_id=self.payment_link.pk,
        )

        self.assertEqual(totals["NGN"], Decimal("15.00"))
        self.assertEqual(totals["USD"], Decimal("25.00"))

    def test_create_inherits_organization_and_context_from_payment_link(self):
        usage = self.create_usage()

        self.assertEqual(
            usage.organization_id,
            self.payment_link.organization_id,
        )
        self.assertEqual(
            usage.context_id,
            self.payment_link.context_id,
        )

    def test_create_accepts_explicit_matching_organization_and_context(self):
        usage = self.create_usage(
            organization_id=self.payment_link.organization_id,
            context_id=self.payment_link.context_id,
        )

        self.assertEqual(
            usage.organization_id,
            self.payment_link.organization_id,
        )
        self.assertEqual(
            usage.context_id,
            self.payment_link.context_id,
        )

    def test_create_normalizes_currency_to_uppercase(self):
        usage = PaymentLinkUsageService.create(
            payment_link_id=self.payment_link.pk,
            currency=" ngn ",
        )

        self.assertEqual(usage.currency, "NGN")

    def test_create_persists_all_supported_configuration_fields(self):
        period_start = timezone.now()
        period_end = period_start + timedelta(days=30)
        usage = self.create_usage(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="create-customer",
            usage_limit=10,
            quantity_limit=20,
            amount_limit=Decimal("500.00"),
            period_start=period_start,
            period_end=period_end,
            metadata={"source": "test"},
        )

        persisted = PaymentLinkUsage.objects.get(pk=usage.pk)

        self.assertEqual(persisted.scope, PaymentLinkUsage.Scope.CUSTOMER)
        self.assertEqual(persisted.scope_reference, "create-customer")
        self.assertEqual(persisted.usage_limit, 10)
        self.assertEqual(persisted.quantity_limit, 20)
        self.assertEqual(persisted.amount_limit, Decimal("500.00"))
        self.assertEqual(persisted.metadata, {"source": "test"})

    def test_create_rejects_missing_payment_link_id(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.create(
                payment_link_id=None,
                currency="NGN",
            )

    def test_create_rejects_missing_currency(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.create(
                payment_link_id=self.payment_link.pk,
                currency="",
            )

    def test_create_rejects_nonexistent_payment_link(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.create(
                payment_link_id="00000000-0000-0000-0000-000000000001",
                currency="NGN",
            )

    def test_create_rejects_fields_outside_create_allowlist(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.create(
                payment_link_id=self.payment_link.pk,
                currency="NGN",
                unexpected_field="not allowed",
            )

    def test_create_rejects_invalid_currency(self):
        with self.assertRaises(ValidationError):
            self.create_usage(currency="NG")

    def test_create_rejects_invalid_scope_reference(self):
        with self.assertRaises(ValidationError):
            self.create_usage(
                scope=PaymentLinkUsage.Scope.CUSTOMER,
                scope_reference="",
            )

    def test_create_rejects_global_scope_reference(self):
        with self.assertRaises(ValidationError):
            self.create_usage(
                scope=PaymentLinkUsage.Scope.GLOBAL,
                scope_reference="not-global",
            )

    def test_create_rejects_invalid_period(self):
        now = timezone.now()

        with self.assertRaises(ValidationError):
            self.create_usage(
                period_start=now,
                period_end=now - timedelta(seconds=1),
            )

    def test_create_rejects_counters_above_configured_limits(self):
        with self.assertRaises(ValidationError):
            self.create_usage(
                usage_count=2,
                usage_limit=1,
                first_used_at=timezone.now(),
                last_used_at=timezone.now(),
            )

    def test_create_rejects_exhausted_status_without_timestamp(self):
        with self.assertRaises(ValidationError):
            self.create_usage(
                status=PaymentLinkUsage.Status.EXHAUSTED,
            )

    def test_create_rejects_metadata_that_is_not_a_dictionary(self):
        with self.assertRaises(ValidationError):
            self.create_usage(metadata=["invalid"])

    def test_create_rejects_duplicate_bucket_for_same_period(self):
        self.create_usage()

        with self.assertRaises(ValidationError):
            self.create_usage()

    def test_update_changes_allowed_configuration_fields(self):
        usage = self.create_usage(
            metadata={"original": True},
        )

        updated = PaymentLinkUsageService.update(
            usage.pk,
            usage_limit=10,
            quantity_limit=20,
            amount_limit=Decimal("100.00"),
            metadata={"updated": True},
        )

        self.assertEqual(updated.usage_limit, 10)
        self.assertEqual(updated.quantity_limit, 20)
        self.assertEqual(updated.amount_limit, Decimal("100.00"))
        self.assertEqual(updated.metadata, {"updated": True})

    def test_update_normalizes_currency(self):
        usage = self.create_usage()

        updated = PaymentLinkUsageService.update(
            usage.pk,
            currency=" usd ",
        )

        self.assertEqual(updated.currency, "USD")

    def test_update_can_change_scope_and_reference(self):
        usage = self.create_usage()

        updated = PaymentLinkUsageService.update(
            usage.pk,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="updated-customer",
        )

        self.assertEqual(updated.scope, PaymentLinkUsage.Scope.CUSTOMER)
        self.assertEqual(updated.scope_reference, "updated-customer")

    def test_update_rejects_counter_fields(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                usage_count=5,
            )

    def test_update_rejects_organization_change(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                organization_id=usage.organization_id,
            )

    def test_update_rejects_unknown_fields(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                unsupported_setting=True,
            )

    def test_update_rejects_exhausted_bucket(self):
        exhausted_at = timezone.now()
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                amount_limit=Decimal("100.00"),
            )

    def test_update_rejects_inactive_bucket(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                amount_limit=Decimal("100.00"),
            )

    def test_update_rejects_invalid_configuration(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.update(
                usage.pk,
                currency="INVALID",
            )

    def test_record_usage_increments_all_counters(self):
        usage = self.create_usage()
        used_at = timezone.now()

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            quantity=3,
            amount=Decimal("25.50"),
            usage_increment=2,
            used_at=used_at,
        )

        self.assertEqual(updated.usage_count, 2)
        self.assertEqual(updated.used_quantity, 3)
        self.assertEqual(updated.used_amount, Decimal("25.50"))
        self.assertEqual(updated.first_used_at, used_at)
        self.assertEqual(updated.last_used_at, used_at)
        self.assertEqual(updated.status, PaymentLinkUsage.Status.ACTIVE)

    def test_record_usage_uses_current_time_when_used_at_is_omitted(self):
        usage = self.create_usage()

        before = timezone.now()
        updated = PaymentLinkUsageService.record_usage(usage.pk)
        after = timezone.now()

        self.assertIsNotNone(updated.first_used_at)
        self.assertGreaterEqual(updated.first_used_at, before)
        self.assertLessEqual(updated.first_used_at, after)

    def test_record_usage_accumulates_existing_counters(self):
        first_used_at = timezone.now() - timedelta(hours=1)
        usage = self.create_usage(
            usage_count=2,
            used_quantity=4,
            used_amount=Decimal("30.00"),
            first_used_at=first_used_at,
            last_used_at=first_used_at,
        )
        second_used_at = timezone.now()

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            quantity=3,
            amount=Decimal("20.00"),
            usage_increment=2,
            used_at=second_used_at,
        )

        self.assertEqual(updated.usage_count, 4)
        self.assertEqual(updated.used_quantity, 7)
        self.assertEqual(updated.used_amount, Decimal("50.00"))
        self.assertEqual(updated.first_used_at, first_used_at)
        self.assertEqual(updated.last_used_at, second_used_at)

    def test_record_usage_merges_metadata(self):
        usage = self.create_usage(
            metadata={"existing": "value", "shared": "old"},
        )

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            metadata={"new": "value", "shared": "new"},
        )

        self.assertEqual(
            updated.metadata,
            {
                "existing": "value",
                "shared": "new",
                "new": "value",
            },
        )

    def test_record_usage_exhausts_bucket_when_usage_limit_is_reached(self):
        usage = self.create_usage(usage_limit=1)
        used_at = timezone.now()

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            used_at=used_at,
        )

        self.assertEqual(updated.status, PaymentLinkUsage.Status.EXHAUSTED)
        self.assertEqual(updated.exhausted_at, used_at)

    def test_record_usage_exhausts_bucket_when_quantity_limit_is_reached(self):
        usage = self.create_usage(quantity_limit=2)

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            quantity=2,
        )

        self.assertEqual(updated.status, PaymentLinkUsage.Status.EXHAUSTED)
        self.assertIsNotNone(updated.exhausted_at)

    def test_record_usage_exhausts_bucket_when_amount_limit_is_reached(self):
        usage = self.create_usage(amount_limit=Decimal("50.00"))

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            amount=Decimal("50.00"),
        )

        self.assertEqual(updated.status, PaymentLinkUsage.Status.EXHAUSTED)
        self.assertIsNotNone(updated.exhausted_at)

    def test_record_usage_rejects_usage_limit_overrun(self):
        usage = self.create_usage(
            usage_count=1,
            usage_limit=2,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                usage_increment=2,
            )

    def test_record_usage_rejects_quantity_limit_overrun(self):
        usage = self.create_usage(quantity_limit=2)

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                quantity=3,
            )

    def test_record_usage_rejects_amount_limit_overrun(self):
        usage = self.create_usage(amount_limit=Decimal("10.00"))

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                amount=Decimal("10.01"),
            )

    def test_record_usage_rejects_inactive_bucket(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(usage.pk)

    def test_record_usage_rejects_exhausted_bucket(self):
        exhausted_at = timezone.now()
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(usage.pk)

    def test_record_usage_rejects_timestamp_before_period(self):
        now = timezone.now()
        usage = self.create_usage(
            period_start=now,
            period_end=now + timedelta(days=1),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                used_at=now - timedelta(seconds=1),
            )

    def test_record_usage_rejects_timestamp_at_period_end(self):
        now = timezone.now()
        period_end = now + timedelta(days=1)
        usage = self.create_usage(
            period_start=now,
            period_end=period_end,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                used_at=period_end,
            )

    def test_record_usage_accepts_timestamp_at_period_start(self):
        now = timezone.now()
        usage = self.create_usage(
            period_start=now,
            period_end=now + timedelta(days=1),
        )

        updated = PaymentLinkUsageService.record_usage(
            usage.pk,
            used_at=now,
        )

        self.assertEqual(updated.first_used_at, now)

    def test_record_usage_rejects_zero_quantity(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                quantity=0,
            )

    def test_record_usage_rejects_negative_quantity(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                quantity=-1,
            )

    def test_record_usage_rejects_boolean_quantity(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                quantity=True,
            )

    def test_record_usage_rejects_fractional_quantity(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                quantity=1.5,
            )

    def test_record_usage_rejects_zero_usage_increment(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                usage_increment=0,
            )

    def test_record_usage_rejects_negative_amount(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                amount=Decimal("-1.00"),
            )

    def test_record_usage_rejects_invalid_amount(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                amount="not-a-number",
            )

    def test_record_usage_rejects_non_finite_amount(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                amount="NaN",
            )

    def test_record_usage_rejects_invalid_timestamp(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                used_at="not-a-datetime",
            )

    def test_record_usage_rejects_non_dictionary_metadata(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                metadata=["invalid"],
            )

    def test_record_usage_does_not_persist_changes_after_validation_failure(self):
        usage = self.create_usage(usage_limit=1)

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.record_usage(
                usage.pk,
                usage_increment=2,
            )

        usage.refresh_from_db()

        self.assertEqual(usage.usage_count, 0)
        self.assertEqual(usage.used_quantity, 0)
        self.assertEqual(usage.used_amount, Decimal("0.00"))

    def test_reverse_usage_decrements_all_counters(self):
        used_at = timezone.now() - timedelta(hours=1)
        usage = self.create_usage(
            usage_count=3,
            used_quantity=5,
            used_amount=Decimal("50.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        updated = PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=2,
            amount=Decimal("20.00"),
            usage_increment=1,
        )

        self.assertEqual(updated.usage_count, 2)
        self.assertEqual(updated.used_quantity, 3)
        self.assertEqual(updated.used_amount, Decimal("30.00"))
        self.assertEqual(updated.first_used_at, used_at)

    def test_reverse_usage_clears_timestamps_when_usage_count_reaches_zero(self):
        used_at = timezone.now()
        usage = self.create_usage(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("10.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        updated = PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=1,
            amount=Decimal("10.00"),
            usage_increment=1,
        )

        self.assertEqual(updated.usage_count, 0)
        self.assertIsNone(updated.first_used_at)
        self.assertIsNone(updated.last_used_at)

    def test_reverse_usage_updates_last_used_at_when_reversal_is_later(self):
        first_used_at = timezone.now() - timedelta(days=2)
        last_used_at = timezone.now() - timedelta(days=1)
        reversed_at = timezone.now()
        usage = self.create_usage(
            usage_count=2,
            used_quantity=2,
            used_amount=Decimal("20.00"),
            first_used_at=first_used_at,
            last_used_at=last_used_at,
        )

        updated = PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=1,
            amount=Decimal("10.00"),
            usage_increment=1,
            reversed_at=reversed_at,
        )

        self.assertEqual(updated.last_used_at, reversed_at)

    def test_reverse_usage_reactivates_exhausted_bucket(self):
        exhausted_at = timezone.now() - timedelta(minutes=1)
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("10.00"),
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )

        updated = PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=1,
            amount=Decimal("10.00"),
            usage_increment=1,
        )

        self.assertEqual(updated.status, PaymentLinkUsage.Status.ACTIVE)
        self.assertIsNone(updated.exhausted_at)

    def test_reverse_usage_merges_metadata(self):
        used_at = timezone.now()
        usage = self.create_usage(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("10.00"),
            first_used_at=used_at,
            last_used_at=used_at,
            metadata={"existing": True},
        )

        updated = PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=1,
            amount=Decimal("10.00"),
            metadata={"reversed": True},
        )

        self.assertEqual(
            updated.metadata,
            {"existing": True, "reversed": True},
        )

    def test_reverse_usage_rejects_more_events_than_recorded(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.reverse_usage(
                usage.pk,
                usage_increment=1,
            )

    def test_reverse_usage_rejects_more_quantity_than_recorded(self):
        usage = self.create_usage(
            usage_count=1,
            used_quantity=1,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.reverse_usage(
                usage.pk,
                quantity=2,
            )

    def test_reverse_usage_rejects_more_amount_than_recorded(self):
        usage = self.create_usage(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("5.00"),
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.reverse_usage(
                usage.pk,
                amount=Decimal("10.00"),
            )

    def test_reverse_usage_rejects_negative_amount(self):
        usage = self.create_usage(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("5.00"),
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.reverse_usage(
                usage.pk,
                amount=Decimal("-1.00"),
            )

    def test_reverse_usage_rejects_invalid_metadata(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.reverse_usage(
                usage.pk,
                metadata=["invalid"],
            )

    def test_activate_changes_inactive_bucket_to_active(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        updated = PaymentLinkUsageService.activate(usage.pk)

        self.assertEqual(updated.status, PaymentLinkUsage.Status.ACTIVE)

    def test_activate_rejects_active_bucket(self):
        usage = self.create_usage()

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.activate(usage.pk)

    def test_activate_rejects_exhausted_bucket(self):
        exhausted_at = timezone.now()
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.activate(usage.pk)

    def test_activate_rejects_inactive_bucket_that_has_reached_a_limit(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
            usage_count=1,
            usage_limit=1,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.activate(usage.pk)

    def test_deactivate_changes_active_bucket_to_inactive(self):
        usage = self.create_usage()

        updated = PaymentLinkUsageService.deactivate(usage.pk)

        self.assertEqual(updated.status, PaymentLinkUsage.Status.INACTIVE)

    def test_deactivate_rejects_inactive_bucket(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.deactivate(usage.pk)

    def test_deactivate_rejects_exhausted_bucket(self):
        exhausted_at = timezone.now()
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=1,
            usage_limit=1,
            first_used_at=exhausted_at,
            last_used_at=exhausted_at,
            exhausted_at=exhausted_at,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.deactivate(usage.pk)

    def test_delete_removes_unused_bucket(self):
        usage = self.create_usage()

        PaymentLinkUsageService.delete(usage.pk)

        self.assertFalse(
            PaymentLinkUsage.objects.filter(pk=usage.pk).exists(),
        )

    def test_delete_rejects_bucket_with_usage_count(self):
        used_at = timezone.now()
        usage = self.create_usage(
            usage_count=1,
            first_used_at=used_at,
            last_used_at=used_at,
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.delete(usage.pk)

        self.assertTrue(
            PaymentLinkUsage.objects.filter(pk=usage.pk).exists(),
        )

    def test_delete_rejects_bucket_with_used_quantity(self):
        usage = self.create_usage(used_quantity=1)

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.delete(usage.pk)

    def test_delete_rejects_bucket_with_used_amount(self):
        usage = self.create_usage(
            used_amount=Decimal("0.01"),
        )

        with self.assertRaises(ValidationError):
            PaymentLinkUsageService.delete(usage.pk)

    def test_delete_allows_inactive_unused_bucket(self):
        usage = self.create_usage(
            status=PaymentLinkUsage.Status.INACTIVE,
        )

        PaymentLinkUsageService.delete(usage.pk)

        self.assertFalse(
            PaymentLinkUsage.objects.filter(pk=usage.pk).exists(),
        )

    def test_get_locked_usage_rejects_missing_identifier(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._get_locked_usage(None)

    def test_get_locked_usage_raises_for_unknown_identifier(self):
        with self.assertRaises(PaymentLinkUsage.DoesNotExist):
            PaymentLinkUsageService._get_locked_usage(
                "00000000-0000-0000-0000-000000000001",
            )

    def test_validate_fields_accepts_allowed_fields(self):
        PaymentLinkUsageService._validate_fields(
            {
                "scope": PaymentLinkUsage.Scope.GLOBAL,
                "metadata": {},
            },
            PaymentLinkUsageService.CREATE_FIELDS,
        )

    def test_validate_fields_rejects_disallowed_fields(self):
        with self.assertRaises(ValidationError) as context:
            PaymentLinkUsageService._validate_fields(
                {"unexpected": True},
                PaymentLinkUsageService.CREATE_FIELDS,
            )

        self.assertIn("unexpected", context.exception.message_dict)

    def test_apply_updates_assigns_values(self):
        usage = self.create_usage()

        PaymentLinkUsageService._apply_updates(
            usage,
            {
                "usage_limit": 10,
                "metadata": {"updated": True},
            },
        )

        self.assertEqual(usage.usage_limit, 10)
        self.assertEqual(usage.metadata, {"updated": True})

    def test_to_decimal_converts_supported_values(self):
        self.assertEqual(
            PaymentLinkUsageService._to_decimal(
                "12.345",
                field="amount",
            ),
            Decimal("12.35"),
        )
        self.assertEqual(
            PaymentLinkUsageService._to_decimal(
                10,
                field="amount",
            ),
            Decimal("10.00"),
        )

    def test_to_decimal_rejects_invalid_value(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_decimal(
                "invalid",
                field="amount",
            )

    def test_to_decimal_rejects_non_finite_value(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_decimal(
                "Infinity",
                field="amount",
            )

    def test_to_positive_integer_accepts_integer_strings(self):
        self.assertEqual(
            PaymentLinkUsageService._to_positive_integer(
                "5",
                field="quantity",
                allow_zero=False,
            ),
            5,
        )
        self.assertEqual(
            PaymentLinkUsageService._to_positive_integer(
                "+0",
                field="quantity",
                allow_zero=True,
            ),
            0,
        )

    def test_to_positive_integer_rejects_boolean(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_positive_integer(
                True,
                field="quantity",
                allow_zero=False,
            )

    def test_to_positive_integer_rejects_fractional_value(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_positive_integer(
                "1.5",
                field="quantity",
                allow_zero=False,
            )

    def test_to_positive_integer_rejects_negative_value(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_positive_integer(
                "-1",
                field="quantity",
                allow_zero=False,
            )

    def test_to_positive_integer_can_allow_zero(self):
        self.assertEqual(
            PaymentLinkUsageService._to_positive_integer(
                0,
                field="usage_increment",
                allow_zero=True,
            ),
            0,
        )

    def test_to_positive_integer_rejects_zero_when_not_allowed(self):
        with self.assertRaises(ValidationError):
            PaymentLinkUsageService._to_positive_integer(
                0,
                field="quantity",
                allow_zero=False,
            )

    def test_record_usage_uses_atomic_transaction(self):
        with patch.object(
            PaymentLinkUsageService,
            "_get_locked_usage",
            wraps=PaymentLinkUsageService._get_locked_usage,
        ) as locked_usage:
            usage = self.create_usage()
            PaymentLinkUsageService.record_usage(usage.pk)

        locked_usage.assert_called_once_with(usage.pk)

    def test_create_does_not_persist_invalid_record(self):
        initial_count = PaymentLinkUsage.objects.count()

        with self.assertRaises(ValidationError):
            self.create_usage(
                scope=PaymentLinkUsage.Scope.CUSTOMER,
                scope_reference="",
            )

        self.assertEqual(
            PaymentLinkUsage.objects.count(),
            initial_count,
        )

    def test_record_usage_persists_updated_counters(self):
        usage = self.create_usage()

        PaymentLinkUsageService.record_usage(
            usage.pk,
            quantity=2,
            amount=Decimal("15.00"),
            usage_increment=1,
        )

        persisted = PaymentLinkUsage.objects.get(pk=usage.pk)

        self.assertEqual(persisted.usage_count, 1)
        self.assertEqual(persisted.used_quantity, 2)
        self.assertEqual(persisted.used_amount, Decimal("15.00"))

    def test_reverse_usage_persists_reversed_counters(self):
        used_at = timezone.now()
        usage = self.create_usage(
            usage_count=2,
            used_quantity=2,
            used_amount=Decimal("20.00"),
            first_used_at=used_at,
            last_used_at=used_at,
        )

        PaymentLinkUsageService.reverse_usage(
            usage.pk,
            quantity=1,
            amount=Decimal("10.00"),
            usage_increment=1,
        )

        persisted = PaymentLinkUsage.objects.get(pk=usage.pk)

        self.assertEqual(persisted.usage_count, 1)
        self.assertEqual(persisted.used_quantity, 1)
        self.assertEqual(persisted.used_amount, Decimal("10.00"))

    def test_service_methods_return_querysets_for_collection_queries(self):
        usage = self.create_usage()

        queryset_methods = (
            lambda: PaymentLinkUsageService.get_records(),
            lambda: PaymentLinkUsageService.get_active_records(),
            lambda: PaymentLinkUsageService.get_records_for_scope(
                PaymentLinkUsage.Scope.GLOBAL,
            ),
            lambda: PaymentLinkUsageService.get_global_records(),
            lambda: PaymentLinkUsageService.get_records_for_organization(
                usage.organization_id,
            ),
            lambda: PaymentLinkUsageService.get_records_for_context(
                usage.context_id,
            ),
            lambda: PaymentLinkUsageService.get_records_for_payment_link(
                self.payment_link.pk,
            ),
            lambda: PaymentLinkUsageService.get_records_by_status(
                PaymentLinkUsage.Status.ACTIVE,
            ),
            lambda: PaymentLinkUsageService.get_records_by_scope(
                PaymentLinkUsage.Scope.GLOBAL,
            ),
        )

        for query_method in queryset_methods:
            with self.subTest(method=query_method):
                self.assertTrue(
                    hasattr(query_method(), "query"),
                )