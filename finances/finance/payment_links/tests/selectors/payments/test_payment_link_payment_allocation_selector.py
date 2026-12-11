from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)
from core.finance.payment_links.selectors.payments.payment_link_payment_allocation_selector import (
    get_active_payment_link_payment_allocations,
    get_committed_payment_link_payment_allocations,
    get_failed_payment_link_payment_allocations,
    get_payment_link_payment_allocation_amounts,
    get_payment_link_payment_allocation_by_external_reference,
    get_payment_link_payment_allocation_by_id,
    get_payment_link_payment_allocation_by_id_or_raise,
    get_payment_link_payment_allocation_by_reference,
    get_payment_link_payment_allocation_choices,
    get_payment_link_payment_allocation_count,
    get_payment_link_payment_allocation_queryset,
    get_payment_link_payment_allocated_amount,
    get_payment_link_payment_allocation_type_choices,
    get_payment_link_payment_allocations,
    get_payment_link_payment_allocations_by_beneficiary,
    get_payment_link_payment_allocations_by_currency,
    get_payment_link_payment_allocations_by_type,
    get_payment_link_payment_allocations_for_context,
    get_payment_link_payment_allocations_for_organization,
    get_payment_link_payment_remaining_allocatable_amount,
    get_pending_payment_link_payment_allocations,
    get_settled_payment_link_payment_allocations,
    get_terminal_payment_link_payment_allocations,
    payment_link_payment_allocation_exists,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkPaymentAllocationSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization_id = uuid4()
        cls.other_organization_id = uuid4()
        cls.context_id = uuid4()
        cls.other_context_id = uuid4()

        cls.payment = cls.create_payment(
            reference="PAY-SELECTOR-001",
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            net_amount=Decimal("1000.00"),
        )
        cls.other_payment = cls.create_payment(
            reference="PAY-SELECTOR-002",
            organization_id=cls.organization_id,
            context_id=cls.other_context_id,
            net_amount=Decimal("500.00"),
        )
        cls.other_organization_payment = cls.create_payment(
            reference="PAY-SELECTOR-003",
            organization_id=cls.other_organization_id,
            context_id=cls.context_id,
            net_amount=Decimal("300.00"),
        )

        cls.pending_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-PENDING-001",
            beneficiary_reference="BENEFICIARY-001",
            beneficiary_name="Alpha Beneficiary",
            destination_reference="ACCOUNT-001",
            amount=Decimal("100.00"),
            status=PaymentLinkPaymentAllocation.Status.PENDING,
            external_reference="EXT-PENDING-001",
            idempotency_key="IDEMPOTENCY-PENDING-001",
            description="Pending allocation for alpha",
            metadata={"source": "checkout", "batch": "alpha"},
        )
        cls.allocated_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-ALLOCATED-001",
            beneficiary_reference="BENEFICIARY-002",
            beneficiary_name="Beta Beneficiary",
            destination_reference="ACCOUNT-002",
            amount=Decimal("200.00"),
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=timezone.now() - timedelta(days=2),
            external_reference="EXT-ALLOCATED-001",
            idempotency_key="IDEMPOTENCY-ALLOCATED-001",
            description="Allocated funds for beta",
            metadata={"source": "api", "batch": "beta"},
        )
        cls.settled_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-SETTLED-001",
            beneficiary_reference="BENEFICIARY-001",
            beneficiary_name="Alpha Beneficiary",
            destination_reference="ACCOUNT-001",
            amount=Decimal("150.00"),
            status=PaymentLinkPaymentAllocation.Status.SETTLED,
            allocated_at=timezone.now() - timedelta(days=3),
            settled_at=timezone.now() - timedelta(days=1),
            external_reference="EXT-SETTLED-001",
            idempotency_key="IDEMPOTENCY-SETTLED-001",
            description="Settled allocation for alpha",
            metadata={"source": "checkout", "batch": "alpha"},
        )
        cls.failed_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-FAILED-001",
            beneficiary_reference="BENEFICIARY-003",
            beneficiary_name="Gamma Beneficiary",
            amount=Decimal("50.00"),
            status=PaymentLinkPaymentAllocation.Status.FAILED,
            failed_at=timezone.now(),
            external_reference="EXT-FAILED-001",
            failure_code="TRANSFER_FAILED",
            failure_message="The destination rejected the transfer.",
            metadata={"source": "api"},
        )
        cls.cancelled_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-CANCELLED-001",
            beneficiary_reference="BENEFICIARY-004",
            beneficiary_name="Delta Beneficiary",
            amount=Decimal("25.00"),
            status=PaymentLinkPaymentAllocation.Status.CANCELLED,
            cancelled_at=timezone.now(),
            external_reference="EXT-CANCELLED-001",
        )
        cls.reversed_allocation = cls.create_allocation(
            payment=cls.payment,
            reference="ALLOC-REVERSED-001",
            beneficiary_reference="BENEFICIARY-005",
            beneficiary_name="Epsilon Beneficiary",
            amount=Decimal("30.00"),
            status=PaymentLinkPaymentAllocation.Status.REVERSED,
            reversed_at=timezone.now(),
            external_reference="EXT-REVERSED-001",
        )
        cls.other_payment_allocation = cls.create_allocation(
            payment=cls.other_payment,
            reference="ALLOC-OTHER-PAYMENT-001",
            beneficiary_reference="BENEFICIARY-006",
            beneficiary_name="Zeta Beneficiary",
            amount=Decimal("75.00"),
            status=PaymentLinkPaymentAllocation.Status.PENDING,
            external_reference="EXT-OTHER-PAYMENT-001",
        )
        cls.other_organization_allocation = cls.create_allocation(
            payment=cls.other_organization_payment,
            reference="ALLOC-OTHER-ORG-001",
            beneficiary_reference="BENEFICIARY-007",
            beneficiary_name="Eta Beneficiary",
            amount=Decimal("60.00"),
            status=PaymentLinkPaymentAllocation.Status.PENDING,
            external_reference="EXT-OTHER-ORG-001",
        )

    @classmethod
    def create_payment(
        cls,
        *,
        reference,
        organization_id,
        context_id,
        net_amount,
    ):
        payment_link = PaymentLinkFactory()
        return PaymentLinkPayment.objects.create(
            payment_link=payment_link,
            reference=reference,
            organization_id=organization_id,
            context_id=context_id,
            amount=net_amount,
            net_amount=net_amount,
            currency="NGN",
            status=PaymentLinkPayment.Status.SUCCEEDED,
        )

    @classmethod
    def create_allocation(
        cls,
        *,
        payment,
        reference,
        beneficiary_reference,
        amount,
        status=PaymentLinkPaymentAllocation.Status.PENDING,
        **extra_fields,
    ):
        return PaymentLinkPaymentAllocation.objects.create(
            payment=payment,
            reference=reference,
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
            beneficiary_reference=beneficiary_reference,
            amount=amount,
            currency=payment.currency,
            status=status,
            **extra_fields,
        )

    def test_base_queryset_returns_allocations(self):
        queryset = get_payment_link_payment_allocation_queryset()

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.count(),
        )
        self.assertEqual(
            queryset.first().pk,
            PaymentLinkPaymentAllocation.objects.order_by("-created_at").first().pk,
        )

    def test_base_queryset_can_disable_select_related(self):
        queryset = get_payment_link_payment_allocation_queryset(
            select_related=False,
        )

        self.assertNotIn("payment", queryset.query.select_related)

    def test_base_queryset_can_enable_prefetch_related(self):
        queryset = get_payment_link_payment_allocation_queryset(
            prefetch_related=True,
        )

        self.assertIn("payment__allocations", queryset._prefetch_related_lookups)

    def test_get_by_id_returns_matching_allocation(self):
        result = get_payment_link_payment_allocation_by_id(
            self.pending_allocation.pk,
        )

        self.assertEqual(result, self.pending_allocation)

    def test_get_by_id_returns_none_for_missing_id(self):
        self.assertIsNone(
            get_payment_link_payment_allocation_by_id(uuid4()),
        )

    def test_get_by_id_returns_none_for_none(self):
        self.assertIsNone(get_payment_link_payment_allocation_by_id(None))

    def test_get_by_id_or_raise_returns_matching_allocation(self):
        result = get_payment_link_payment_allocation_by_id_or_raise(
            self.pending_allocation.pk,
        )

        self.assertEqual(result, self.pending_allocation)

    def test_get_by_id_or_raise_raises_for_missing_id(self):
        with self.assertRaises(
            PaymentLinkPaymentAllocation.DoesNotExist,
        ):
            get_payment_link_payment_allocation_by_id_or_raise(uuid4())

    def test_get_by_reference_returns_matching_allocation(self):
        result = get_payment_link_payment_allocation_by_reference(
            self.pending_allocation.reference,
        )

        self.assertEqual(result, self.pending_allocation)

    def test_get_by_reference_returns_none_for_missing_reference(self):
        self.assertIsNone(
            get_payment_link_payment_allocation_by_reference(
                "MISSING-REFERENCE",
            ),
        )

    def test_get_by_reference_returns_none_for_empty_reference(self):
        self.assertIsNone(get_payment_link_payment_allocation_by_reference(""))

    def test_get_by_external_reference_returns_matching_queryset(self):
        queryset = get_payment_link_payment_allocation_by_external_reference(
            "EXT-SETTLED-001",
        )

        self.assertQuerySetEqual(
            queryset,
            [self.settled_allocation],
            transform=lambda allocation: allocation,
        )

    def test_get_by_external_reference_returns_empty_queryset_for_empty_value(self):
        queryset = get_payment_link_payment_allocation_by_external_reference("")

        self.assertFalse(queryset.exists())

    def test_filter_allocations_by_payment_id(self):
        queryset = get_payment_link_payment_allocations(
            payment_id=self.payment.pk,
        )

        self.assertEqual(
            set(queryset.values_list("payment_id", flat=True)),
            {self.payment.pk},
        )

    def test_filter_allocations_by_payment_reference(self):
        queryset = get_payment_link_payment_allocations(
            payment_reference=self.payment.reference,
        )

        self.assertEqual(
            queryset.count(),
            6,
        )

    def test_filter_allocations_by_organization(self):
        queryset = get_payment_link_payment_allocations(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            queryset.count(),
            7,
        )

    def test_filter_allocations_by_context(self):
        queryset = get_payment_link_payment_allocations(
            context_id=self.context_id,
        )

        self.assertEqual(
            queryset.count(),
            7,
        )

    def test_filter_allocations_by_reference(self):
        queryset = get_payment_link_payment_allocations(
            reference=self.pending_allocation.reference,
        )

        self.assertQuerySetEqual(
            queryset,
            [self.pending_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_type(self):
        queryset = get_payment_link_payment_allocations(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
        )

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.filter(
                allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
            ).count(),
        )

    def test_filter_allocations_by_status(self):
        queryset = get_payment_link_payment_allocations(
            status=PaymentLinkPaymentAllocation.Status.PENDING,
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.other_payment_allocation.pk,
                self.other_organization_allocation.pk,
            },
        )

    def test_filter_allocations_by_multiple_statuses(self):
        queryset = get_payment_link_payment_allocations(
            statuses=[
                PaymentLinkPaymentAllocation.Status.ALLOCATED,
                PaymentLinkPaymentAllocation.Status.SETTLED,
            ],
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.allocated_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_by_beneficiary_reference_case_insensitively(self):
        queryset = get_payment_link_payment_allocations(
            beneficiary_reference="beneficiary-001",
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_by_beneficiary_name(self):
        queryset = get_payment_link_payment_allocations(
            beneficiary_name="alpha",
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_by_destination_reference(self):
        queryset = get_payment_link_payment_allocations(
            destination_reference="account-001",
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_by_external_reference(self):
        queryset = get_payment_link_payment_allocations(
            external_reference="ext-settled-001",
        )

        self.assertQuerySetEqual(
            queryset,
            [self.settled_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_idempotency_key(self):
        queryset = get_payment_link_payment_allocations(
            idempotency_key="IDEMPOTENCY-PENDING-001",
        )

        self.assertQuerySetEqual(
            queryset,
            [self.pending_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_currency_normalizes_case(self):
        queryset = get_payment_link_payment_allocations(currency="ngn")

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.filter(currency="NGN").count(),
        )

    def test_filter_allocations_by_minimum_amount(self):
        queryset = get_payment_link_payment_allocations(
            min_amount="100.00",
        )

        self.assertTrue(
            all(
                allocation.amount >= Decimal("100.00")
                for allocation in queryset
            ),
        )

    def test_filter_allocations_by_maximum_amount(self):
        queryset = get_payment_link_payment_allocations(
            max_amount="75.00",
        )

        self.assertTrue(
            all(
                allocation.amount <= Decimal("75.00")
                for allocation in queryset
            ),
        )

    def test_filter_allocations_by_amount_range(self):
        queryset = get_payment_link_payment_allocations(
            min_amount="50.00",
            max_amount="150.00",
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
                self.failed_allocation.pk,
                self.other_payment_allocation.pk,
                self.other_organization_allocation.pk,
            },
        )

    def test_filter_allocations_by_created_date_range(self):
        now = timezone.now()

        queryset = get_payment_link_payment_allocations(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.filter(
                created_at__gte=now - timedelta(days=1),
                created_at__lte=now + timedelta(days=1),
            ).count(),
        )

    def test_filter_allocations_by_allocated_date_range(self):
        queryset = get_payment_link_payment_allocations(
            allocated_after=timezone.now() - timedelta(days=3),
            allocated_before=timezone.now(),
        )

        self.assertQuerySetEqual(
            queryset,
            [self.allocated_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_settled_date_range(self):
        queryset = get_payment_link_payment_allocations(
            settled_after=timezone.now() - timedelta(days=2),
            settled_before=timezone.now(),
        )

        self.assertQuerySetEqual(
            queryset,
            [self.settled_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_failed_date_range(self):
        queryset = get_payment_link_payment_allocations(
            failed_after=timezone.now() - timedelta(days=1),
            failed_before=timezone.now(),
        )

        self.assertQuerySetEqual(
            queryset,
            [self.failed_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_search_matches_allocation_fields(self):
        queryset = get_payment_link_payment_allocations(
            search="Gamma Beneficiary",
        )

        self.assertQuerySetEqual(
            queryset,
            [self.failed_allocation],
            transform=lambda allocation: allocation,
        )

    def test_filter_allocations_by_search_matches_payment_reference(self):
        queryset = get_payment_link_payment_allocations(
            search=self.payment.reference,
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.allocated_allocation.pk,
                self.settled_allocation.pk,
                self.failed_allocation.pk,
                self.cancelled_allocation.pk,
                self.reversed_allocation.pk,
            },
        )

    def test_filter_allocations_by_search_matches_payment_provider_reference(self):
        self.payment.provider_reference = "PROVIDER-REFERENCE-SEARCH"
        self.payment.save(update_fields=["provider_reference"])

        queryset = get_payment_link_payment_allocations(
            search="PROVIDER-REFERENCE-SEARCH",
        )

        self.assertEqual(
            set(queryset.values_list("payment_id", flat=True)),
            {self.payment.pk},
        )

    def test_filter_allocations_by_metadata(self):
        queryset = get_payment_link_payment_allocations(
            metadata_filters={"source": "checkout"},
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_supports_multiple_metadata_keys(self):
        queryset = get_payment_link_payment_allocations(
            metadata_filters={
                "source": "checkout",
                "batch": "alpha",
            },
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_filter_allocations_can_disable_select_related(self):
        queryset = get_payment_link_payment_allocations(
            select_related=False,
        )

        self.assertFalse(queryset.query.select_related)

    def test_filter_allocations_supports_single_field_ordering(self):
        queryset = get_payment_link_payment_allocations(
            ordering="amount",
        )

        self.assertEqual(
            list(queryset.values_list("amount", flat=True)),
            sorted(
                queryset.values_list("amount", flat=True),
            ),
        )

    def test_filter_allocations_supports_multiple_field_ordering(self):
        queryset = get_payment_link_payment_allocations(
            ordering=("status", "-amount"),
        )

        self.assertEqual(
            list(queryset),
            list(
                PaymentLinkPaymentAllocation.objects.select_related("payment").order_by(
                    "status",
                    "-amount",
                ),
            ),
        )

    def test_pending_selector_returns_only_pending_allocations(self):
        queryset = get_pending_payment_link_payment_allocations()

        self.assertTrue(
            all(
                allocation.status == PaymentLinkPaymentAllocation.Status.PENDING
                for allocation in queryset
            ),
        )

    def test_pending_selector_can_filter_by_payment(self):
        queryset = get_pending_payment_link_payment_allocations(
            payment_id=self.payment.pk,
        )

        self.assertQuerySetEqual(
            queryset,
            [self.pending_allocation],
            transform=lambda allocation: allocation,
        )

    def test_committed_selector_returns_allocated_and_settled(self):
        queryset = get_committed_payment_link_payment_allocations()

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.allocated_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_committed_selector_can_filter_by_payment(self):
        queryset = get_committed_payment_link_payment_allocations(
            payment_id=self.other_payment.pk,
        )

        self.assertFalse(queryset.exists())

    def test_settled_selector_returns_only_settled_allocations(self):
        queryset = get_settled_payment_link_payment_allocations()

        self.assertQuerySetEqual(
            queryset,
            [self.settled_allocation],
            transform=lambda allocation: allocation,
        )

    def test_settled_selector_can_filter_by_payment(self):
        queryset = get_settled_payment_link_payment_allocations(
            payment_id=self.other_payment.pk,
        )

        self.assertFalse(queryset.exists())

    def test_failed_selector_returns_only_failed_allocations(self):
        queryset = get_failed_payment_link_payment_allocations()

        self.assertQuerySetEqual(
            queryset,
            [self.failed_allocation],
            transform=lambda allocation: allocation,
        )

    def test_failed_selector_can_filter_by_payment(self):
        queryset = get_failed_payment_link_payment_allocations(
            payment_id=self.other_payment.pk,
        )

        self.assertFalse(queryset.exists())

    def test_active_selector_includes_pending_allocated_and_settled(self):
        queryset = get_active_payment_link_payment_allocations()

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.allocated_allocation.pk,
                self.settled_allocation.pk,
                self.other_payment_allocation.pk,
            },
        )

    def test_active_selector_can_filter_by_payment(self):
        queryset = get_active_payment_link_payment_allocations(
            payment_id=self.payment.pk,
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.allocated_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_terminal_selector_includes_settled_failed_cancelled_and_reversed(self):
        queryset = get_terminal_payment_link_payment_allocations()

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.settled_allocation.pk,
                self.failed_allocation.pk,
                self.cancelled_allocation.pk,
                self.reversed_allocation.pk,
            },
        )

    def test_terminal_selector_can_filter_by_payment(self):
        queryset = get_terminal_payment_link_payment_allocations(
            payment_id=self.other_payment.pk,
        )

        self.assertFalse(queryset.exists())

    def test_selector_filters_allocations_by_type(self):
        queryset = get_payment_link_payment_allocations_by_type(
            PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
        )

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.filter(
                allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
            ).count(),
        )

    def test_selector_filters_allocations_by_beneficiary_case_insensitively(self):
        queryset = get_payment_link_payment_allocations_by_beneficiary(
            "beneficiary-001",
        )

        self.assertEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.pending_allocation.pk,
                self.settled_allocation.pk,
            },
        )

    def test_selector_returns_empty_queryset_for_empty_beneficiary(self):
        queryset = get_payment_link_payment_allocations_by_beneficiary("")

        self.assertFalse(queryset.exists())

    def test_selector_filters_allocations_by_currency_case_insensitively(self):
        queryset = get_payment_link_payment_allocations_by_currency("ngn")

        self.assertEqual(
            queryset.count(),
            PaymentLinkPaymentAllocation.objects.filter(currency="NGN").count(),
        )

    def test_selector_returns_empty_queryset_for_empty_currency(self):
        queryset = get_payment_link_payment_allocations_by_currency("")

        self.assertFalse(queryset.exists())

    def test_selector_filters_allocations_by_organization(self):
        queryset = get_payment_link_payment_allocations_for_organization(
            self.organization_id,
        )

        self.assertEqual(
            queryset.count(),
            7,
        )

    def test_selector_returns_empty_queryset_for_missing_organization_id(self):
        queryset = get_payment_link_payment_allocations_for_organization(None)

        self.assertFalse(queryset.exists())

    def test_selector_filters_allocations_by_context(self):
        queryset = get_payment_link_payment_allocations_for_context(
            self.context_id,
        )

        self.assertEqual(
            queryset.count(),
            7,
        )

    def test_selector_returns_empty_queryset_for_missing_context_id(self):
        queryset = get_payment_link_payment_allocations_for_context(None)

        self.assertFalse(queryset.exists())

    def test_count_selector_returns_total_allocation_count(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(),
            PaymentLinkPaymentAllocation.objects.count(),
        )

    def test_count_selector_filters_by_payment(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(
                payment_id=self.payment.pk,
            ),
            6,
        )

    def test_count_selector_filters_by_organization(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(
                organization_id=self.organization_id,
            ),
            7,
        )

    def test_count_selector_filters_by_context(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(
                context_id=self.context_id,
            ),
            7,
        )

    def test_count_selector_filters_by_type(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(
                allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
            ),
            PaymentLinkPaymentAllocation.objects.filter(
                allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
            ).count(),
        )

    def test_count_selector_filters_by_status(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(
                status=PaymentLinkPaymentAllocation.Status.SETTLED,
            ),
            1,
        )

    def test_count_selector_normalizes_currency(self):
        self.assertEqual(
            get_payment_link_payment_allocation_count(currency="ngn"),
            PaymentLinkPaymentAllocation.objects.filter(currency="NGN").count(),
        )

    def test_amounts_selector_returns_total_and_count(self):
        result = get_payment_link_payment_allocation_amounts()

        expected_total = PaymentLinkPaymentAllocation.objects.aggregate(
            total=__import__("django.db.models", fromlist=["Sum"]).Sum("amount"),
        )["total"]

        self.assertEqual(
            result,
            {
                "total_amount": expected_total or Decimal("0.00"),
                "count": Decimal(
                    PaymentLinkPaymentAllocation.objects.count(),
                ),
            },
        )

    def test_amounts_selector_filters_by_payment(self):
        result = get_payment_link_payment_allocation_amounts(
            payment_id=self.payment.pk,
        )

        self.assertEqual(result["total_amount"], Decimal("555.00"))
        self.assertEqual(result["count"], Decimal("6"))

    def test_amounts_selector_filters_by_organization(self):
        result = get_payment_link_payment_allocation_amounts(
            organization_id=self.organization_id,
        )

        self.assertEqual(result["total_amount"], Decimal("630.00"))
        self.assertEqual(result["count"], Decimal("7"))

    def test_amounts_selector_filters_by_context(self):
        result = get_payment_link_payment_allocation_amounts(
            context_id=self.context_id,
        )

        self.assertEqual(result["total_amount"], Decimal("615.00"))
        self.assertEqual(result["count"], Decimal("7"))

    def test_amounts_selector_filters_by_statuses(self):
        result = get_payment_link_payment_allocation_amounts(
            statuses=[
                PaymentLinkPaymentAllocation.Status.ALLOCATED,
                PaymentLinkPaymentAllocation.Status.SETTLED,
            ],
        )

        self.assertEqual(result["total_amount"], Decimal("350.00"))
        self.assertEqual(result["count"], Decimal("2"))

    def test_amounts_selector_filters_by_type(self):
        result = get_payment_link_payment_allocation_amounts(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
        )

        self.assertEqual(
            result["count"],
            Decimal(
                PaymentLinkPaymentAllocation.objects.filter(
                    allocation_type=PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
                ).count(),
            ),
        )

    def test_amounts_selector_normalizes_currency(self):
        result = get_payment_link_payment_allocation_amounts(currency="ngn")

        self.assertEqual(
            result["count"],
            Decimal(
                PaymentLinkPaymentAllocation.objects.filter(
                    currency="NGN",
                ).count(),
            ),
        )

    def test_allocated_amount_selector_returns_committed_total(self):
        self.assertEqual(
            get_payment_link_payment_allocated_amount(self.payment.pk),
            Decimal("350.00"),
        )

    def test_allocated_amount_selector_returns_zero_for_none(self):
        self.assertEqual(
            get_payment_link_payment_allocated_amount(None),
            Decimal("0.00"),
        )

    def test_allocated_amount_selector_returns_zero_for_payment_without_committed_allocations(self):
        self.assertEqual(
            get_payment_link_payment_allocated_amount(self.other_payment.pk),
            Decimal("0.00"),
        )

    def test_remaining_allocatable_amount_selector_returns_net_less_committed(self):
        self.assertEqual(
            get_payment_link_payment_remaining_allocatable_amount(
                self.payment.pk,
            ),
            Decimal("650.00"),
        )

    def test_remaining_allocatable_amount_selector_returns_net_for_unallocated_payment(self):
        self.assertEqual(
            get_payment_link_payment_remaining_allocatable_amount(
                self.other_payment.pk,
            ),
            Decimal("500.00"),
        )

    def test_remaining_allocatable_amount_selector_returns_zero_for_none(self):
        self.assertEqual(
            get_payment_link_payment_remaining_allocatable_amount(None),
            Decimal("0.00"),
        )

    def test_remaining_allocatable_amount_selector_returns_zero_for_missing_payment(self):
        self.assertEqual(
            get_payment_link_payment_remaining_allocatable_amount(uuid4()),
            Decimal("0.00"),
        )

    def test_exists_selector_matches_allocation_id(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                allocation_id=self.pending_allocation.pk,
            ),
        )

    def test_exists_selector_matches_reference(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                reference=self.pending_allocation.reference,
            ),
        )

    def test_exists_selector_matches_payment_id(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                payment_id=self.payment.pk,
            ),
        )

    def test_exists_selector_matches_idempotency_key(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                idempotency_key="IDEMPOTENCY-PENDING-001",
            ),
        )

    def test_exists_selector_matches_external_reference(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                external_reference="EXT-PENDING-001",
            ),
        )

    def test_exists_selector_combines_supplied_identifiers(self):
        self.assertTrue(
            payment_link_payment_allocation_exists(
                reference=self.pending_allocation.reference,
                payment_id=self.payment.pk,
                idempotency_key="IDEMPOTENCY-PENDING-001",
            ),
        )

    def test_exists_selector_returns_false_when_identifiers_do_not_match_same_record(self):
        self.assertFalse(
            payment_link_payment_allocation_exists(
                reference=self.pending_allocation.reference,
                external_reference="EXT-SETTLED-001",
            ),
        )

    def test_exists_selector_returns_false_when_no_identifiers_are_supplied(self):
        self.assertFalse(payment_link_payment_allocation_exists())

    def test_exists_selector_returns_false_for_unknown_identifier(self):
        self.assertFalse(
            payment_link_payment_allocation_exists(
                reference="UNKNOWN-ALLOCATION",
            ),
        )

    def test_status_choices_match_model_choices(self):
        self.assertEqual(
            get_payment_link_payment_allocation_choices(),
            list(PaymentLinkPaymentAllocation.Status.choices),
        )

    def test_allocation_type_choices_match_model_choices(self):
        self.assertEqual(
            get_payment_link_payment_allocation_type_choices(),
            list(PaymentLinkPaymentAllocation.AllocationType.choices),
        )