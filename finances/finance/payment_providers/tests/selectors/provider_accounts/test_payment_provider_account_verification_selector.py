from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_account_verification_selector import (
    get_accounts_with_pending_verifications,
    get_approved_payment_provider_account_verifications,
    get_expired_payment_provider_account_verifications,
    get_in_progress_payment_provider_account_verifications,
    get_latest_approved_payment_provider_account_verification,
    get_latest_payment_provider_account_verification,
    get_latest_payment_provider_account_verification_for_type,
    get_latest_verification_per_account,
    get_payment_provider_account_verification_by_external_reference_or_none,
    get_payment_provider_account_verification_by_id,
    get_payment_provider_account_verification_by_id_or_raise,
    get_payment_provider_account_verification_counts_by_status,
    get_payment_provider_account_verification_counts_by_type,
    get_payment_provider_account_verification_for_account,
    get_payment_provider_account_verification_summary,
    get_payment_provider_account_verifications,
    get_payment_provider_account_verifications_expiring_soon,
    get_payment_provider_account_verifications_for_review,
    get_payment_provider_account_verifications_queryset_for_account,
    get_payment_provider_account_verifications_with_evidence,
    get_payment_provider_account_verifications_with_related_users,
    get_payment_provider_account_verifications_without_expiration,
    get_pending_payment_provider_account_verifications,
    get_rejected_payment_provider_account_verifications,
    get_terminal_payment_provider_account_verifications,
    get_verifications_requiring_information,
)
from tests.factories.payment_provider_account_verification_factory import (
    PaymentProviderAccountVerificationFactory,
)

Verification = PaymentProviderAccountVerification


pytestmark = pytest.mark.django_db


@pytest.fixture
def account():
    return PaymentProviderAccountVerificationFactory().payment_provider_account


@pytest.fixture
def second_account():
    return PaymentProviderAccountVerificationFactory().payment_provider_account


def create_verification(account=None, **kwargs):
    """
    Create a verification using the project's model factory.

    The factory supplies a valid payment provider account when one is not
    explicitly provided.
    """
    if account is not None:
        kwargs["payment_provider_account"] = account

    return PaymentProviderAccountVerificationFactory(**kwargs)


def create_terminal_verification(account, status, **kwargs):
    """Create a valid verification with a terminal lifecycle status."""
    requested_at = kwargs.pop(
        "requested_at",
        timezone.now() - timedelta(hours=2),
    )
    started_at = kwargs.pop("started_at", requested_at)
    completed_at = kwargs.pop(
        "completed_at",
        requested_at + timedelta(minutes=30),
    )

    if status == Verification.Status.REJECTED:
        kwargs.setdefault("rejection_reason", "Verification requirements were not met.")

    if status == Verification.Status.FAILED:
        kwargs.setdefault("failure_reason", "The verification process failed.")

    return create_verification(
        account,
        status=status,
        requested_at=requested_at,
        started_at=started_at,
        completed_at=completed_at,
        **kwargs,
    )


class TestGetPaymentProviderAccountVerifications:
    def test_returns_all_verifications(self, account):
        first = create_verification(account)
        second = create_verification(account)

        results = get_payment_provider_account_verifications()

        assert set(results) >= {first, second}

    def test_filters_by_account(self, account, second_account):
        matching = create_verification(account)
        create_verification(second_account)

        results = get_payment_provider_account_verifications(account=account)

        assert list(results) == [matching]

    def test_filters_by_account_id(self, account, second_account):
        matching = create_verification(account)
        create_verification(second_account)

        results = get_payment_provider_account_verifications(
            account_id=account.pk,
        )

        assert list(results) == [matching]

    def test_filters_by_verification_type(self, account):
        matching = create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        results = get_payment_provider_account_verifications(
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert list(results) == [matching]

    def test_filters_by_status(self, account):
        matching = create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        results = get_payment_provider_account_verifications(
            status=Verification.Status.PENDING,
        )

        assert list(results) == [matching]

    def test_filters_by_verification_method(self, account):
        matching = create_verification(
            account,
            verification_method=Verification.VerificationMethod.MANUAL_REVIEW,
        )
        create_verification(
            account,
            verification_method=Verification.VerificationMethod.PROVIDER_API,
        )

        results = get_payment_provider_account_verifications(
            verification_method=Verification.VerificationMethod.MANUAL_REVIEW,
        )

        assert list(results) == [matching]

    def test_filters_by_initiated_by(self, account):
        matching = create_verification(
            account,
            initiated_by=Verification.InitiatedBy.ADMIN,
        )
        create_verification(
            account,
            initiated_by=Verification.InitiatedBy.SYSTEM,
        )

        results = get_payment_provider_account_verifications(
            initiated_by=Verification.InitiatedBy.ADMIN,
        )

        assert list(results) == [matching]

    def test_filters_by_external_reference(self, account):
        matching = create_verification(
            account,
            external_reference="external-reference-001",
        )
        create_verification(
            account,
            external_reference="external-reference-002",
        )

        results = get_payment_provider_account_verifications(
            external_reference=" external-reference-001 ",
        )

        assert list(results) == [matching]

    def test_filters_by_provider_reference(self, account):
        matching = create_verification(
            account,
            provider_reference="provider-reference-001",
        )
        create_verification(
            account,
            provider_reference="provider-reference-002",
        )

        results = get_payment_provider_account_verifications(
            provider_reference=" provider-reference-001 ",
        )

        assert list(results) == [matching]

    def test_filters_terminal_records(self, account):
        terminal = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )
        create_verification(account, status=Verification.Status.PENDING)

        results = get_payment_provider_account_verifications(is_terminal=True)

        assert list(results) == [terminal]

    def test_excludes_terminal_records_when_is_terminal_is_false(self, account):
        pending = create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )

        results = get_payment_provider_account_verifications(is_terminal=False)

        assert list(results) == [pending]

    def test_filters_expired_records(self, account):
        now = timezone.now()
        expired = create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=1),
        )
        create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now + timedelta(hours=1),
        )
        create_verification(account, expires_at=None)

        results = get_payment_provider_account_verifications(is_expired=True)

        assert list(results) == [expired]

    def test_filters_non_expired_records(self, account):
        now = timezone.now()
        active = create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now + timedelta(hours=1),
        )
        no_expiration = create_verification(account, expires_at=None)
        create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=1),
        )

        results = get_payment_provider_account_verifications(is_expired=False)

        assert set(results) == {active, no_expiration}

    def test_filters_requested_date_range(self, account):
        now = timezone.now()
        start = now - timedelta(days=2)
        end = now - timedelta(days=1)

        matching = create_verification(
            account,
            requested_at=start + timedelta(hours=2),
        )
        create_verification(
            account,
            requested_at=now - timedelta(hours=1),
        )

        results = get_payment_provider_account_verifications(
            requested_from=start,
            requested_to=end,
        )

        assert list(results) == [matching]

    def test_filters_completed_date_range(self, account):
        now = timezone.now()
        start = now - timedelta(days=2)
        end = now - timedelta(days=1)

        matching = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=start,
            completed_at=start + timedelta(hours=2),
        )
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=start,
            completed_at=now - timedelta(hours=1),
        )

        results = get_payment_provider_account_verifications(
            completed_from=start,
            completed_to=end,
        )

        assert list(results) == [matching]

    def test_filters_expiration_date_range(self, account):
        now = timezone.now()
        matching = create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=2),
        )
        create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now + timedelta(days=2),
        )

        results = get_payment_provider_account_verifications(
            expires_before=now - timedelta(hours=1),
            expires_after=now - timedelta(days=1),
        )

        assert list(results) == [matching]

    def test_search_matches_verification_text_fields(self, account):
        matching = create_verification(
            account,
            title="Business registration review",
        )
        create_verification(
            account,
            title="Identity document review",
        )

        results = get_payment_provider_account_verifications(
            search="business registration",
        )

        assert list(results) == [matching]

    def test_blank_search_does_not_restrict_results(self, account):
        first = create_verification(account)
        second = create_verification(account)

        results = get_payment_provider_account_verifications(search="   ")

        assert set(results) >= {first, second}

    def test_accepts_a_supplied_queryset(self, account, second_account):
        matching = create_verification(account)
        create_verification(second_account)

        base_queryset = Verification.objects.filter(
            payment_provider_account=account,
        )
        results = get_payment_provider_account_verifications(
            queryset=base_queryset,
        )

        assert list(results) == [matching]

    def test_orders_by_requested_at_descending(self, account):
        older = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=2),
        )
        newer = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=1),
        )

        results = list(
            get_payment_provider_account_verifications(account=account)
        )

        assert results.index(newer) < results.index(older)

    def test_selects_related_objects(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verifications(
            account=account,
        ).get(pk=verification.pk)

        with pytest.raises(AttributeError):
            result.payment_provider_account_id_that_does_not_exist

        assert result.payment_provider_account.pk == account.pk


class TestVerificationLookupSelectors:
    def test_get_by_id_returns_matching_record(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_by_id(
            verification.pk,
        )

        assert result == verification

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert (
            get_payment_provider_account_verification_by_id(uuid4())
            is None
        )

    def test_get_by_id_or_raise_returns_matching_record(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_by_id_or_raise(
            verification.pk,
        )

        assert result == verification

    def test_get_by_id_or_raise_raises_for_unknown_id(self):
        with pytest.raises(Verification.DoesNotExist):
            get_payment_provider_account_verification_by_id_or_raise(
                uuid4(),
            )

    def test_get_for_account_returns_matching_record(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_for_account(
            account,
            verification.pk,
        )

        assert result == verification

    def test_get_for_account_does_not_return_another_accounts_record(
        self,
        account,
        second_account,
    ):
        verification = create_verification(second_account)

        result = get_payment_provider_account_verification_for_account(
            account,
            verification.pk,
        )

        assert result is None

    def test_get_by_external_reference_returns_matching_record(self, account):
        verification = create_verification(
            account,
            external_reference="external-verification-123",
            verification_type=Verification.VerificationType.IDENTITY,
        )

        result = (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "external-verification-123",
            )
        )

        assert result == verification

    def test_get_by_external_reference_returns_none_for_unknown_reference(self):
        result = (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "unknown-reference",
            )
        )

        assert result is None

    def test_get_by_external_reference_returns_none_for_blank_reference(self):
        assert (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "",
            )
            is None
        )

    def test_get_by_external_reference_filters_by_type(self, account):
        matching = create_verification(
            account,
            external_reference="shared-reference",
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            account,
            external_reference="shared-reference",
            verification_type=Verification.VerificationType.BUSINESS,
        )

        result = (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "shared-reference",
                verification_type=Verification.VerificationType.IDENTITY,
            )
        )

        assert result == matching

    def test_get_by_external_reference_filters_by_account(self, account, second_account):
        matching = create_verification(
            account,
            external_reference="shared-reference",
        )
        create_verification(
            second_account,
            external_reference="shared-reference",
        )

        result = (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "shared-reference",
                account=account,
            )
        )

        assert result == matching

    def test_get_by_external_reference_filters_by_account_id(
        self,
        account,
        second_account,
    ):
        matching = create_verification(
            account,
            external_reference="shared-reference",
        )
        create_verification(
            second_account,
            external_reference="shared-reference",
        )

        result = (
            get_payment_provider_account_verification_by_external_reference_or_none(
                "shared-reference",
                account_id=account.pk,
            )
        )

        assert result == matching


class TestLatestVerificationSelectors:
    def test_get_latest_verification_for_account(self, account):
        older = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=2),
        )
        newer = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=1),
        )

        result = get_latest_payment_provider_account_verification(account)

        assert result == newer
        assert result != older

    def test_get_latest_verification_filters_by_type(self, account):
        create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
            requested_at=timezone.now() - timedelta(days=1),
        )
        latest_business = create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
            requested_at=timezone.now(),
        )

        result = get_latest_payment_provider_account_verification_for_type(
            account,
            Verification.VerificationType.BUSINESS,
        )

        assert result == latest_business

    def test_get_latest_verification_filters_by_status(self, account):
        create_verification(
            account,
            status=Verification.Status.PENDING,
            requested_at=timezone.now(),
        )
        latest_approved = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(hours=2),
        )

        result = get_latest_payment_provider_account_verification(
            account,
            status=Verification.Status.APPROVED,
        )

        assert result == latest_approved

    def test_get_latest_approved_verification(self, account):
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(days=2),
        )
        latest = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(days=1),
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
            requested_at=timezone.now(),
        )

        result = get_latest_approved_payment_provider_account_verification(
            account,
        )

        assert result == latest

    def test_get_latest_approved_verification_filters_by_type(self, account):
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            verification_type=Verification.VerificationType.BUSINESS,
        )
        latest_identity = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        result = get_latest_approved_payment_provider_account_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert result == latest_identity

    def test_get_latest_verification_returns_none_when_no_match(self, account):
        assert get_latest_payment_provider_account_verification(account) is None

    def test_get_latest_verification_per_account_returns_each_accounts_latest(
        self,
        account,
        second_account,
    ):
        create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=2),
        )
        latest_first = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=1),
        )
        create_verification(
            second_account,
            requested_at=timezone.now() - timedelta(days=3),
        )
        latest_second = create_verification(
            second_account,
            requested_at=timezone.now() - timedelta(hours=1),
        )

        results = get_latest_verification_per_account()

        assert set(results) == {latest_first, latest_second}

    def test_get_latest_verification_per_account_filters_by_type(
        self,
        account,
        second_account,
    ):
        create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
            requested_at=timezone.now() - timedelta(days=1),
        )
        latest_identity_first = create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
            requested_at=timezone.now(),
        )
        create_verification(
            second_account,
            verification_type=Verification.VerificationType.BUSINESS,
            requested_at=timezone.now() - timedelta(days=2),
        )
        latest_identity_second = create_verification(
            second_account,
            verification_type=Verification.VerificationType.IDENTITY,
            requested_at=timezone.now() - timedelta(hours=1),
        )

        results = get_latest_verification_per_account(
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert set(results) == {
            latest_identity_first,
            latest_identity_second,
        }

    def test_get_latest_verification_per_account_filters_by_status(
        self,
        account,
        second_account,
    ):
        create_verification(
            account,
            status=Verification.Status.PENDING,
            requested_at=timezone.now(),
        )
        latest_approved_first = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(hours=2),
        )
        latest_approved_second = create_terminal_verification(
            second_account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(hours=1),
        )

        results = get_latest_verification_per_account(
            status=Verification.Status.APPROVED,
        )

        assert set(results) == {
            latest_approved_first,
            latest_approved_second,
        }


class TestLifecycleVerificationSelectors:
    def test_get_pending_verifications(self, account):
        pending = create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        results = get_pending_payment_provider_account_verifications(
            account,
        )

        assert list(results) == [pending]

    def test_get_pending_verifications_by_account_id(self, account, second_account):
        matching = create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            second_account,
            status=Verification.Status.PENDING,
        )

        results = get_pending_payment_provider_account_verifications(
            account_id=account.pk,
        )

        assert list(results) == [matching]

    def test_get_in_progress_verifications(self, account):
        in_progress = create_verification(
            account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )

        results = get_in_progress_payment_provider_account_verifications(
            account,
        )

        assert list(results) == [in_progress]

    def test_get_verifications_requiring_information(self, account):
        requiring_information = create_verification(
            account,
            status=Verification.Status.REQUIRES_INFORMATION,
            information_requested="Upload a current business document.",
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )

        results = get_verifications_requiring_information(account)

        assert list(results) == [requiring_information]

    def test_get_terminal_verifications(self, account):
        approved = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )
        rejected = create_terminal_verification(
            account,
            Verification.Status.REJECTED,
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )

        results = get_terminal_payment_provider_account_verifications(
            account,
        )

        assert set(results) == {approved, rejected}

    def test_get_expired_verifications(self, account):
        now = timezone.now()
        expired = create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=1),
        )
        create_verification(
            account,
            requested_at=now - timedelta(days=2),
            expires_at=now + timedelta(hours=1),
        )
        create_verification(account, expires_at=None)

        results = get_expired_payment_provider_account_verifications(
            account,
            at=now,
        )

        assert list(results) == [expired]

    def test_get_approved_verifications(self, account):
        approved = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )
        create_terminal_verification(
            account,
            Verification.Status.REJECTED,
        )

        results = get_approved_payment_provider_account_verifications(
            account,
        )

        assert list(results) == [approved]

    def test_get_approved_verifications_filters_by_type(self, account):
        matching = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        results = get_approved_payment_provider_account_verifications(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert list(results) == [matching]

    def test_get_rejected_verifications(self, account):
        rejected = create_terminal_verification(
            account,
            Verification.Status.REJECTED,
        )
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )

        results = get_rejected_payment_provider_account_verifications(
            account,
        )

        assert list(results) == [rejected]

    def test_get_rejected_verifications_filters_by_type(self, account):
        matching = create_terminal_verification(
            account,
            Verification.Status.REJECTED,
            verification_type=Verification.VerificationType.BUSINESS,
        )
        create_terminal_verification(
            account,
            Verification.Status.REJECTED,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        results = get_rejected_payment_provider_account_verifications(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        assert list(results) == [matching]

    def test_get_verifications_expiring_soon(self, account):
        now = timezone.now()
        expiring = create_verification(
            account,
            requested_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=3),
        )
        create_verification(
            account,
            requested_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=10),
        )
        create_verification(
            account,
            requested_at=now - timedelta(days=1),
            expires_at=now - timedelta(hours=1),
        )

        results = get_payment_provider_account_verifications_expiring_soon(
            account=account,
            within=timedelta(days=7),
            at=now,
        )

        assert list(results) == [expiring]

    def test_expiring_soon_excludes_terminal_verifications(self, account):
        now = timezone.now()
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=now - timedelta(days=1),
            completed_at=now - timedelta(hours=2),
            expires_at=now + timedelta(days=2),
        )
        pending = create_verification(
            account,
            requested_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=2),
        )

        results = get_payment_provider_account_verifications_expiring_soon(
            account=account,
            at=now,
        )

        assert list(results) == [pending]

    def test_get_verifications_without_expiration(self, account):
        without_expiration = create_verification(
            account,
            expires_at=None,
        )
        create_verification(
            account,
            expires_at=timezone.now() + timedelta(days=3),
        )

        results = get_payment_provider_account_verifications_without_expiration(
            account,
        )

        assert list(results) == [without_expiration]


class TestVerificationAggregationSelectors:
    def test_counts_verifications_by_status(self, account):
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        counts = get_payment_provider_account_verification_counts_by_status(
            account,
        )

        assert counts == {
            Verification.Status.PENDING: 2,
            Verification.Status.IN_PROGRESS: 1,
        }

    def test_counts_verifications_by_type(self, account):
        create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        counts = get_payment_provider_account_verification_counts_by_type(
            account,
        )

        assert counts == {
            Verification.VerificationType.IDENTITY: 2,
            Verification.VerificationType.BUSINESS: 1,
        }

    def test_status_counts_can_be_filtered_by_account_id(
        self,
        account,
        second_account,
    ):
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            second_account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        counts = get_payment_provider_account_verification_counts_by_status(
            account_id=account.pk,
        )

        assert counts == {Verification.Status.PENDING: 1}

    def test_type_counts_can_be_filtered_by_account_id(
        self,
        account,
        second_account,
    ):
        create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            second_account,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        counts = get_payment_provider_account_verification_counts_by_type(
            account_id=account.pk,
        )

        assert counts == {Verification.VerificationType.IDENTITY: 1}

    def test_summary_returns_status_counts_and_latest_record(self, account):
        older = create_verification(
            account,
            status=Verification.Status.PENDING,
            requested_at=timezone.now() - timedelta(days=2),
        )
        latest = create_terminal_verification(
            account,
            Verification.Status.APPROVED,
            requested_at=timezone.now() - timedelta(days=1),
        )

        summary = get_payment_provider_account_verification_summary(account)

        assert summary["total"] == 2
        assert summary["approved"] == 1
        assert summary["pending"] == 1
        assert summary["rejected"] == 0
        assert summary["in_progress"] == 0
        assert summary["requires_information"] == 0
        assert summary["terminal"] == 1
        assert summary["latest"]["id"] == latest.pk
        assert summary["latest"]["id"] != older.pk

    def test_summary_for_account_without_verifications(self, account):
        summary = get_payment_provider_account_verification_summary(account)

        assert summary["total"] == 0
        assert summary["approved"] == 0
        assert summary["rejected"] == 0
        assert summary["pending"] == 0
        assert summary["in_progress"] == 0
        assert summary["requires_information"] == 0
        assert summary["terminal"] == 0
        assert summary["latest"] is None


class TestAccountAndRelatedRecordSelectors:
    def test_get_accounts_with_pending_verifications(self, account, second_account):
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            second_account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        results = get_accounts_with_pending_verifications()

        assert account in results
        assert second_account not in results

    def test_get_accounts_with_pending_verifications_returns_unique_accounts(
        self,
        account,
    ):
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        create_verification(
            account,
            status=Verification.Status.PENDING,
        )

        results = list(get_accounts_with_pending_verifications())

        assert results.count(account) == 1

    def test_get_accounts_with_pending_verifications_returns_empty_queryset(self):
        assert not get_accounts_with_pending_verifications().exists()

    def test_get_verifications_with_related_users(self, account):
        verification = create_verification(account)

        results = get_payment_provider_account_verifications_with_related_users()

        assert verification in results
        assert results.query.select_related is not False

    def test_get_verifications_with_evidence(self, account):
        with_evidence = create_verification(
            account,
            evidence_reference="secure://evidence/business-registration",
        )
        create_verification(
            account,
            evidence_reference="",
            evidence_references=["secure://evidence/supporting-document"],
        )

        results = get_payment_provider_account_verifications_with_evidence()

        assert list(results) == [with_evidence]

    def test_get_verifications_for_review_includes_pending_and_information_requests(
        self,
        account,
    ):
        pending = create_verification(
            account,
            status=Verification.Status.PENDING,
        )
        requires_information = create_verification(
            account,
            status=Verification.Status.REQUIRES_INFORMATION,
            information_requested="Provide additional details.",
        )
        create_verification(
            account,
            status=Verification.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )
        create_terminal_verification(
            account,
            Verification.Status.APPROVED,
        )

        results = get_payment_provider_account_verifications_for_review(
            account=account,
        )

        assert set(results) == {pending, requires_information}

    def test_get_verifications_queryset_for_account_returns_full_history(
        self,
        account,
        second_account,
    ):
        first = create_verification(account)
        second = create_verification(account)
        create_verification(second_account)

        results = get_payment_provider_account_verifications_queryset_for_account(
            account,
        )

        assert set(results) == {first, second}

    def test_get_verifications_queryset_for_account_orders_newest_first(
        self,
        account,
    ):
        older = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=2),
        )
        newer = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=1),
        )

        results = list(
            get_payment_provider_account_verifications_queryset_for_account(
                account,
            )
        )

        assert results[0] == newer
        assert results[1] == older


class TestSelectorQuerysetBehavior:
    def test_main_selector_returns_queryset(self):
        result = get_payment_provider_account_verifications()

        assert hasattr(result, "filter")
        assert hasattr(result, "select_related")

    def test_main_selector_does_not_evaluate_queryset_until_needed(self):
        queryset = get_payment_provider_account_verifications()

        assert queryset._result_cache is None

    def test_related_user_selector_returns_queryset(self):
        queryset = get_payment_provider_account_verifications_with_related_users()

        assert hasattr(queryset, "filter")
        assert hasattr(queryset, "select_related")

    def test_latest_per_account_selector_returns_queryset(self):
        queryset = get_latest_verification_per_account()

        assert hasattr(queryset, "filter")
        assert hasattr(queryset, "select_related")

    def test_selector_results_are_limited_to_supplied_base_queryset(
        self,
        account,
        second_account,
    ):
        matching = create_verification(account)
        create_verification(second_account)

        base_queryset = Verification.objects.filter(
            payment_provider_account=account,
        )

        results = get_payment_provider_account_verifications(
            queryset=base_queryset,
            status=Verification.Status.PENDING,
        )

        assert list(results) == [matching]