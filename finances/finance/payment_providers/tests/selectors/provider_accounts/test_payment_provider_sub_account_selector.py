from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import FieldError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)
from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_sub_account_selector import (
    count_payment_provider_sub_accounts,
    count_payment_provider_sub_accounts_by_status,
    filter_payment_provider_sub_accounts,
    get_active_payment_provider_sub_accounts,
    get_disconnected_payment_provider_sub_accounts,
    get_inactive_payment_provider_sub_accounts,
    get_payment_provider_sub_account_by_external_id,
    get_payment_provider_sub_account_by_id,
    get_payment_provider_sub_account_by_id_or_none,
    get_payment_provider_sub_account_by_reference,
    get_payment_provider_sub_account_count_by_parent,
    get_payment_provider_sub_account_counts_by_parent,
    get_payment_provider_sub_account_queryset,
    get_payment_provider_sub_account_queryset_for_export,
    get_payment_provider_sub_account_queryset_for_update,
    get_payment_provider_sub_accounts,
    get_payment_provider_sub_accounts_by_external_id,
    get_payment_provider_sub_accounts_by_status,
    get_payment_provider_sub_accounts_for_provider,
    get_payment_provider_sub_accounts_for_provider_account,
    get_payment_provider_sub_accounts_for_reconciliation,
    get_payment_provider_sub_accounts_with_connection_errors,
    get_payment_provider_sub_accounts_with_inactive_parent,
    get_pending_payment_provider_sub_accounts,
    get_recently_created_payment_provider_sub_accounts,
    get_recently_status_changed_payment_provider_sub_accounts,
    get_rejected_payment_provider_sub_accounts,
    get_suspended_payment_provider_sub_accounts,
    payment_provider_sub_account_exists,
    payment_provider_sub_account_external_id_exists,
    payment_provider_sub_account_reference_exists,
    search_payment_provider_sub_accounts,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)
from core.platform.organizations.tests.factories.organization_factory import (
    OrganizationFactory,
)


SubAccount = PaymentProviderSubAccount


@pytest.fixture
def provider_type():
    return PaymentProviderTypeFactory()


@pytest.fixture
def provider(provider_type):
    return PaymentProviderFactory(provider_type=provider_type)


@pytest.fixture
def organization():
    return OrganizationFactory()


@pytest.fixture
def provider_account(provider, organization):
    return PaymentProviderAccount.objects.create(
        account_name="Primary Provider Account",
        account_reference=f"account-{uuid4().hex[:12]}",
        organization=organization,
        payment_provider=provider,
        status=PaymentProviderAccount.Status.ACTIVE,
        is_active=True,
    )


@pytest.fixture
def second_provider_account(provider, organization):
    return PaymentProviderAccount.objects.create(
        account_name="Secondary Provider Account",
        account_reference=f"account-{uuid4().hex[:12]}",
        organization=organization,
        payment_provider=provider,
        status=PaymentProviderAccount.Status.ACTIVE,
        is_active=True,
    )


@pytest.fixture
def another_provider():
    provider_type = PaymentProviderTypeFactory()
    return PaymentProviderFactory(provider_type=provider_type)


@pytest.fixture
def another_organization():
    return OrganizationFactory()


@pytest.fixture
def another_provider_account(another_provider, another_organization):
    return PaymentProviderAccount.objects.create(
        account_name="Other Provider Account",
        account_reference=f"account-{uuid4().hex[:12]}",
        organization=another_organization,
        payment_provider=another_provider,
        status=PaymentProviderAccount.Status.ACTIVE,
        is_active=True,
    )


@pytest.fixture
def make_sub_account():
    def _make(
        *,
        payment_provider_account,
        name=None,
        reference=None,
        external_sub_account_id="",
        status=SubAccount.Status.PENDING,
        is_active=False,
        connection_error="",
        last_status_changed_at=None,
        metadata=None,
    ):
        return SubAccount.objects.create(
            payment_provider_account=payment_provider_account,
            name=name or f"Sub-account {uuid4().hex[:8]}",
            reference=reference or f"ref-{uuid4().hex[:12]}",
            external_sub_account_id=external_sub_account_id,
            status=status,
            is_active=is_active,
            connection_error=connection_error,
            last_status_changed_at=last_status_changed_at,
            metadata={} if metadata is None else metadata,
        )

    return _make


@pytest.fixture
def sub_account(provider_account, make_sub_account):
    return make_sub_account(payment_provider_account=provider_account)


@pytest.fixture
def populated_sub_accounts(
    provider_account,
    make_sub_account,
):
    pending = make_sub_account(
        payment_provider_account=provider_account,
        name="Pending Settlement",
        reference="pending-settlement",
        status=SubAccount.Status.PENDING,
        is_active=False,
    )
    suspended = make_sub_account(
        payment_provider_account=provider_account,
        name="Suspended Merchant",
        reference="suspended-merchant",
        status=SubAccount.Status.SUSPENDED,
        is_active=False,
    )
    rejected = make_sub_account(
        payment_provider_account=provider_account,
        name="Rejected Merchant",
        reference="rejected-merchant",
        status=SubAccount.Status.REJECTED,
        is_active=False,
    )
    disconnected = make_sub_account(
        payment_provider_account=provider_account,
        name="Disconnected Merchant",
        reference="disconnected-merchant",
        status=SubAccount.Status.DISCONNECTED,
        is_active=False,
    )
    with_error = make_sub_account(
        payment_provider_account=provider_account,
        name="Connection Error Merchant",
        reference="connection-error-merchant",
        status=SubAccount.Status.INACTIVE,
        is_active=False,
        connection_error="Provider connection timed out",
    )

    return {
        "pending": pending,
        "suspended": suspended,
        "rejected": rejected,
        "disconnected": disconnected,
        "with_error": with_error,
    }


@pytest.mark.django_db
class TestPaymentProviderSubAccountBaseQueryset:
    def test_returns_all_sub_accounts(self, provider_account, make_sub_account):
        first = make_sub_account(payment_provider_account=provider_account)
        second = make_sub_account(payment_provider_account=provider_account)

        queryset = get_payment_provider_sub_account_queryset()

        assert set(queryset.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_eagerly_loads_related_objects_by_default(
        self,
        provider_account,
        make_sub_account,
    ):
        sub_account = make_sub_account(
            payment_provider_account=provider_account,
        )

        queryset = get_payment_provider_sub_account_queryset()

        with CaptureQueriesContext(connection) as captured:
            result = queryset.get(pk=sub_account.pk)
            _ = result.payment_provider_account.account_name
            _ = result.payment_provider_account.payment_provider.name

        assert len(captured) == 1

    def test_can_disable_eager_relation_loading(
        self,
        provider_account,
        make_sub_account,
    ):
        sub_account = make_sub_account(
            payment_provider_account=provider_account,
        )

        queryset = get_payment_provider_sub_account_queryset(
            with_relations=False,
        )

        assert queryset.query.select_related is False
        assert queryset.get(pk=sub_account.pk).pk == sub_account.pk

    def test_applies_custom_ordering(
        self,
        provider_account,
        make_sub_account,
    ):
        first = make_sub_account(
            payment_provider_account=provider_account,
            name="Zulu",
        )
        second = make_sub_account(
            payment_provider_account=provider_account,
            name="Alpha",
        )

        result = list(
            get_payment_provider_sub_account_queryset(
                ordering=("name",),
            )
        )

        assert result.index(second) < result.index(first)


@pytest.mark.django_db
class TestPaymentProviderSubAccountRetrieval:
    def test_get_by_id_returns_matching_record(self, sub_account):
        result = get_payment_provider_sub_account_by_id(sub_account.pk)

        assert result == sub_account

    def test_get_by_id_raises_for_missing_record(self):
        with pytest.raises(SubAccount.DoesNotExist):
            get_payment_provider_sub_account_by_id(uuid4())

    def test_get_by_id_or_none_returns_matching_record(self, sub_account):
        result = get_payment_provider_sub_account_by_id_or_none(
            sub_account.pk,
        )

        assert result == sub_account

    def test_get_by_id_or_none_returns_none_for_missing_record(self):
        assert (
            get_payment_provider_sub_account_by_id_or_none(uuid4())
            is None
        )

    def test_get_by_reference_scopes_to_parent_account(
        self,
        provider_account,
        make_sub_account,
    ):
        sub_account = make_sub_account(
            payment_provider_account=provider_account,
            reference="parent-scoped-reference",
        )

        result = get_payment_provider_sub_account_by_reference(
            payment_provider_account=provider_account,
            reference="parent-scoped-reference",
        )

        assert result == sub_account

    def test_get_by_reference_raises_when_not_found(self, provider_account):
        with pytest.raises(SubAccount.DoesNotExist):
            get_payment_provider_sub_account_by_reference(
                payment_provider_account=provider_account,
                reference="missing-reference",
            )

    def test_get_by_external_id_returns_matching_record(
        self,
        provider_account,
        make_sub_account,
    ):
        sub_account = make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="external-123",
        )

        result = get_payment_provider_sub_account_by_external_id(
            external_sub_account_id="external-123",
        )

        assert result == sub_account

    def test_get_by_external_id_can_scope_to_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="shared-external-id",
        )
        expected = make_sub_account(
            payment_provider_account=another_provider_account,
            external_sub_account_id="shared-external-id",
        )

        result = get_payment_provider_sub_account_by_external_id(
            payment_provider_account=another_provider_account,
            external_sub_account_id="shared-external-id",
        )

        assert result == expected

    def test_get_by_external_id_raises_when_not_found(self):
        with pytest.raises(SubAccount.DoesNotExist):
            get_payment_provider_sub_account_by_external_id(
                external_sub_account_id="unknown-external-id",
            )


@pytest.mark.django_db
class TestPaymentProviderSubAccountCollectionSelectors:
    def test_get_sub_accounts_filters_by_parent_instance(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )

        result = get_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_filters_by_parent_id(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )

        result = get_payment_provider_sub_accounts(
            payment_provider_account_id=provider_account.pk,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_filters_by_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        another_provider,
        another_organization,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )
        other_account = PaymentProviderAccount.objects.create(
            account_name="Different Provider Account",
            account_reference=f"account-{uuid4().hex[:12]}",
            organization=another_organization,
            payment_provider=another_provider,
            status=PaymentProviderAccount.Status.ACTIVE,
            is_active=True,
        )
        make_sub_account(payment_provider_account=other_account)

        result = get_payment_provider_sub_accounts(
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_filters_by_provider_id(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )

        result = get_payment_provider_sub_accounts(
            payment_provider_id=provider.pk,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_filters_by_status(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = get_payment_provider_sub_accounts(
            status=SubAccount.Status.SUSPENDED,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_filters_by_active_flag(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            is_active=True,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            is_active=False,
        )

        result = get_payment_provider_sub_accounts(is_active=True)

        assert list(result) == [expected]

    def test_get_sub_accounts_can_disable_related_loading(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(payment_provider_account=provider_account)

        queryset = get_payment_provider_sub_accounts(
            with_relations=False,
        )

        assert queryset.query.select_related is False

    def test_get_sub_accounts_for_provider_account(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = get_payment_provider_sub_accounts_for_provider_account(
            provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        assert list(result) == [expected]

    def test_get_sub_accounts_for_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        another_provider,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )

        result = get_payment_provider_sub_accounts_for_provider(provider)

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountLifecycleSelectors:
    def test_active_selector_requires_active_sub_account_and_parent(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
            is_active=True,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=False,
        )

        result = get_active_payment_provider_sub_accounts()

        assert list(result) == [expected]

    def test_active_selector_can_scope_to_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )

        result = get_active_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_active_selector_can_scope_to_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.ACTIVE,
            is_active=True,
        )

        result = get_active_payment_provider_sub_accounts(
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_inactive_selector_returns_only_inactive_sub_accounts(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            is_active=True,
        )

        assert list(get_inactive_payment_provider_sub_accounts()) == [
            expected,
        ]

    def test_inactive_selector_supports_status_and_parent_filters(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.REJECTED,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.REJECTED,
            is_active=False,
        )

        result = get_inactive_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
            status=SubAccount.Status.REJECTED,
        )

        assert list(result) == [expected]

    @pytest.mark.parametrize(
        ("selector", "status"),
        [
            (
                get_pending_payment_provider_sub_accounts,
                SubAccount.Status.PENDING,
            ),
            (
                get_suspended_payment_provider_sub_accounts,
                SubAccount.Status.SUSPENDED,
            ),
            (
                get_rejected_payment_provider_sub_accounts,
                SubAccount.Status.REJECTED,
            ),
            (
                get_disconnected_payment_provider_sub_accounts,
                SubAccount.Status.DISCONNECTED,
            ),
        ],
    )
    def test_status_specific_selectors(
        self,
        provider_account,
        make_sub_account,
        selector,
        status,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=status,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING
            if status != SubAccount.Status.PENDING
            else SubAccount.Status.SUSPENDED,
        )

        assert list(selector()) == [expected]

    def test_pending_selector_supports_parent_filter(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = get_pending_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_suspended_selector_supports_provider_filter(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = get_suspended_payment_provider_sub_accounts(
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_rejected_selector_supports_parent_filter(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.REJECTED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.REJECTED,
        )

        result = get_rejected_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_disconnected_selector_supports_parent_filter(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.DISCONNECTED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.DISCONNECTED,
        )

        result = get_disconnected_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountSearchAndFiltering:
    @pytest.mark.parametrize(
        ("field", "term"),
        [
            ("name", "settlement"),
            ("reference", "reference-token"),
            ("external_sub_account_id", "external-token"),
            ("connection_error", "timeout"),
        ],
    )
    def test_search_matches_sub_account_fields(
        self,
        provider_account,
        make_sub_account,
        field,
        term,
    ):
        values = {
            "name": "Ordinary Name",
            "reference": "ordinary-reference",
            "external_sub_account_id": "ordinary-external",
            "connection_error": "",
        }
        values[field] = (
            f"Settlement {term}"
            if field == "name"
            else term
        )
        expected = make_sub_account(
            payment_provider_account=provider_account,
            **values,
        )
        make_sub_account(payment_provider_account=provider_account)

        result = search_payment_provider_sub_accounts(term.upper())

        assert list(result) == [expected]

    def test_search_matches_parent_account_name(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )

        result = search_payment_provider_sub_accounts("primary provider")

        assert list(result) == [expected]

    def test_search_can_filter_by_parent_status_and_active_flag(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            name="Matching Merchant",
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            name="Matching Merchant",
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            name="Matching Merchant",
            status=SubAccount.Status.PENDING,
            is_active=False,
        )

        result = search_payment_provider_sub_accounts(
            "Matching",
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )

        assert list(result) == [expected]

    def test_search_with_empty_term_returns_all_matching_records(
        self,
        provider_account,
        make_sub_account,
    ):
        first = make_sub_account(
            payment_provider_account=provider_account,
        )
        second = make_sub_account(
            payment_provider_account=provider_account,
        )

        result = search_payment_provider_sub_accounts("   ")

        assert set(result) == {first, second}

    def test_filter_function_accepts_default_queryset(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = filter_payment_provider_sub_accounts(
            statuses=SubAccount.Status.SUSPENDED,
        )

        assert list(result) == [expected]

    def test_filter_function_preserves_supplied_queryset(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            name="Scoped Merchant",
        )
        make_sub_account(
            payment_provider_account=provider_account,
            name="Other Merchant",
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            name="Scoped Merchant",
        )

        base_queryset = SubAccount.objects.filter(
            payment_provider_account=provider_account,
        )
        result = filter_payment_provider_sub_accounts(
            base_queryset,
            search_term="Scoped",
        )

        assert list(result) == [expected]

    def test_filter_accepts_single_status_string(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = filter_payment_provider_sub_accounts(
            statuses=SubAccount.Status.SUSPENDED,
        )

        assert list(result) == [expected]

    def test_filter_accepts_multiple_statuses(
        self,
        provider_account,
        make_sub_account,
    ):
        suspended = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        rejected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.REJECTED,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = filter_payment_provider_sub_accounts(
            statuses=[
                SubAccount.Status.SUSPENDED,
                SubAccount.Status.REJECTED,
            ],
        )

        assert set(result) == {suspended, rejected}

    def test_filter_supports_parent_and_provider_ids(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )

        result = filter_payment_provider_sub_accounts(
            payment_provider_account_id=provider_account.pk,
            payment_provider_id=provider.pk,
        )

        assert list(result) == [expected]

    def test_filter_supports_active_flag(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            is_active=True,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            is_active=False,
        )

        result = filter_payment_provider_sub_accounts(is_active=True)

        assert list(result) == [expected]

    def test_filter_supports_created_updated_and_status_changed_ranges(
        self,
        provider_account,
        make_sub_account,
    ):
        changed_at = timezone.now() - timedelta(days=2)
        expected = make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=changed_at,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now() - timedelta(days=10),
        )

        result = filter_payment_provider_sub_accounts(
            created_after=expected.created_at - timedelta(seconds=1),
            created_before=expected.created_at + timedelta(seconds=1),
            updated_after=expected.updated_at - timedelta(seconds=1),
            updated_before=expected.updated_at + timedelta(seconds=1),
            status_changed_after=changed_at - timedelta(seconds=1),
            status_changed_before=changed_at + timedelta(seconds=1),
        )

        assert list(result) == [expected]

    def test_filter_can_include_only_records_with_connection_errors(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Provider timeout",
        )
        make_sub_account(payment_provider_account=provider_account)

        result = filter_payment_provider_sub_accounts(
            with_connection_errors=True,
        )

        assert list(result) == [expected]

    def test_filter_can_exclude_records_with_connection_errors(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Provider timeout",
        )

        result = filter_payment_provider_sub_accounts(
            with_connection_errors=False,
        )

        assert list(result) == [expected]

    def test_filter_returns_distinct_records(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            name="Distinct Merchant",
        )

        result = filter_payment_provider_sub_accounts(
            search_term="Distinct",
        )

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountStatusAndExternalIdSelectors:
    def test_get_by_status_returns_matching_records(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = get_payment_provider_sub_accounts_by_status(
            SubAccount.Status.SUSPENDED,
        )

        assert list(result) == [expected]

    def test_get_by_status_supports_parent_and_provider_filters(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = get_payment_provider_sub_accounts_by_status(
            SubAccount.Status.SUSPENDED,
            payment_provider_account=provider_account,
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_get_by_external_id_returns_queryset(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="external-account-1",
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            external_sub_account_id="external-account-2",
        )

        result = get_payment_provider_sub_accounts_by_external_id(
            "external-account-1",
        )

        assert list(result) == [expected]

    def test_get_by_external_id_can_filter_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="shared-external",
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            external_sub_account_id="shared-external",
        )

        result = get_payment_provider_sub_accounts_by_external_id(
            "shared-external",
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountConnectionAndReconciliation:
    def test_connection_error_selector_returns_error_records(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Provider unavailable",
        )
        make_sub_account(payment_provider_account=provider_account)

        assert list(
            get_payment_provider_sub_accounts_with_connection_errors()
        ) == [expected]

    def test_connection_error_selector_supports_parent_filter(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Provider unavailable",
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            connection_error="Provider unavailable",
        )

        result = get_payment_provider_sub_accounts_with_connection_errors(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_reconciliation_selector_includes_lifecycle_review_states(
        self,
        provider_account,
        make_sub_account,
    ):
        suspended = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        rejected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.REJECTED,
        )
        disconnected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.DISCONNECTED,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = get_payment_provider_sub_accounts_for_reconciliation()

        assert set(result) == {suspended, rejected, disconnected}

    def test_reconciliation_selector_includes_error_records(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
            connection_error="Provider connection failed",
        )

        result = get_payment_provider_sub_accounts_for_reconciliation()

        assert list(result) == [expected]

    def test_reconciliation_selector_can_filter_by_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = get_payment_provider_sub_accounts_for_reconciliation(
            payment_provider_account=provider_account,
        )

        assert list(result) == [expected]

    def test_reconciliation_selector_can_filter_by_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.DISCONNECTED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.DISCONNECTED,
        )

        result = get_payment_provider_sub_accounts_for_reconciliation(
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_inactive_parent_selector_returns_records_with_inactive_parent(
        self,
        provider,
        organization,
        make_sub_account,
    ):
        inactive_parent = PaymentProviderAccount.objects.create(
            account_name="Inactive Parent Account",
            account_reference=f"account-{uuid4().hex[:12]}",
            organization=organization,
            payment_provider=provider,
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
        )
        expected = make_sub_account(
            payment_provider_account=inactive_parent,
            is_active=False,
        )

        result = get_payment_provider_sub_accounts_with_inactive_parent()

        assert list(result) == [expected]

    def test_inactive_parent_selector_can_filter_by_provider(
        self,
        provider,
        organization,
        another_provider,
        another_organization,
        make_sub_account,
    ):
        inactive_parent = PaymentProviderAccount.objects.create(
            account_name="Inactive Parent Account",
            account_reference=f"account-{uuid4().hex[:12]}",
            organization=organization,
            payment_provider=provider,
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
        )
        other_inactive_parent = PaymentProviderAccount.objects.create(
            account_name="Other Inactive Parent Account",
            account_reference=f"account-{uuid4().hex[:12]}",
            organization=another_organization,
            payment_provider=another_provider,
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
        )
        expected = make_sub_account(
            payment_provider_account=inactive_parent,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=other_inactive_parent,
            is_active=False,
        )

        result = get_payment_provider_sub_accounts_with_inactive_parent(
            payment_provider=provider,
        )

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountDateAndRecentSelectors:
    def test_recently_created_returns_newest_first(
        self,
        provider_account,
        make_sub_account,
    ):
        first = make_sub_account(
            payment_provider_account=provider_account,
        )
        second = make_sub_account(
            payment_provider_account=provider_account,
        )
        third = make_sub_account(
            payment_provider_account=provider_account,
        )

        result = list(
            get_recently_created_payment_provider_sub_accounts(),
        )

        assert result.index(third) < result.index(second)
        assert result.index(second) < result.index(first)

    def test_recently_created_supports_limit(
        self,
        provider_account,
        make_sub_account,
    ):
        records = [
            make_sub_account(payment_provider_account=provider_account)
            for _ in range(3)
        ]

        result = list(
            get_recently_created_payment_provider_sub_accounts(limit=2),
        )

        assert len(result) == 2
        assert result == list(
            get_recently_created_payment_provider_sub_accounts()
        )[:2]
        assert all(record in records for record in result)

    def test_recently_created_supports_parent_and_provider_filters(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
        )

        result = get_recently_created_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
            payment_provider=provider,
        )

        assert list(result) == [expected]

    def test_recently_status_changed_excludes_null_timestamps(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now() - timedelta(hours=1),
        )
        make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=None,
        )

        assert list(
            get_recently_status_changed_payment_provider_sub_accounts()
        ) == [expected]

    def test_recently_status_changed_returns_newest_first(
        self,
        provider_account,
        make_sub_account,
    ):
        older = make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now() - timedelta(days=2),
        )
        newer = make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now() - timedelta(hours=1),
        )

        result = list(
            get_recently_status_changed_payment_provider_sub_accounts(),
        )

        assert result.index(newer) < result.index(older)

    def test_recently_status_changed_supports_limit_and_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now(),
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            last_status_changed_at=timezone.now(),
        )

        result = get_recently_status_changed_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
            limit=1,
        )

        assert list(result) == [expected]


@pytest.mark.django_db
class TestPaymentProviderSubAccountExistenceSelectors:
    def test_exists_by_reference(self, sub_account):
        assert payment_provider_sub_account_exists(
            payment_provider_account=sub_account.payment_provider_account,
            reference=sub_account.reference,
        )

    def test_exists_by_external_id(self, provider_account, make_sub_account):
        make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="provider-sub-001",
        )

        assert payment_provider_sub_account_exists(
            payment_provider_account=provider_account,
            external_sub_account_id="provider-sub-001",
        )

    def test_exists_returns_false_without_identity_filters(self):
        assert not payment_provider_sub_account_exists()

    def test_exists_returns_false_for_unknown_identity(self, provider_account):
        assert not payment_provider_sub_account_exists(
            payment_provider_account=provider_account,
            reference="unknown-reference",
            external_sub_account_id="unknown-external-id",
        )

    def test_exists_can_search_across_parent_accounts(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            reference="global-reference",
        )

        assert payment_provider_sub_account_exists(
            reference="global-reference",
        )

    def test_exists_can_exclude_current_record(self, sub_account):
        assert not payment_provider_sub_account_exists(
            payment_provider_account=sub_account.payment_provider_account,
            reference=sub_account.reference,
            exclude_id=sub_account.pk,
        )

    def test_reference_exists(self, sub_account):
        assert payment_provider_sub_account_reference_exists(
            payment_provider_account=sub_account.payment_provider_account,
            reference=sub_account.reference,
        )

    def test_reference_exists_returns_false_for_unknown_reference(
        self,
        provider_account,
    ):
        assert not payment_provider_sub_account_reference_exists(
            payment_provider_account=provider_account,
            reference="missing-reference",
        )

    def test_reference_exists_can_exclude_current_record(self, sub_account):
        assert not payment_provider_sub_account_reference_exists(
            payment_provider_account=sub_account.payment_provider_account,
            reference=sub_account.reference,
            exclude_id=sub_account.pk,
        )

    def test_external_id_exists(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            external_sub_account_id="external-exists-001",
        )

        assert payment_provider_sub_account_external_id_exists(
            payment_provider_account=provider_account,
            external_sub_account_id="external-exists-001",
        )

    def test_external_id_exists_returns_false_for_empty_value(
        self,
        provider_account,
    ):
        assert not payment_provider_sub_account_external_id_exists(
            payment_provider_account=provider_account,
            external_sub_account_id="",
        )

    def test_external_id_exists_can_exclude_current_record(self, sub_account):
        sub_account.external_sub_account_id = "external-exists-002"
        sub_account.save(update_fields=["external_sub_account_id"])

        assert not payment_provider_sub_account_external_id_exists(
            payment_provider_account=sub_account.payment_provider_account,
            external_sub_account_id="external-exists-002",
            exclude_id=sub_account.pk,
        )


@pytest.mark.django_db
class TestPaymentProviderSubAccountAggregations:
    def test_count_all_sub_accounts(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(payment_provider_account=provider_account)
        make_sub_account(payment_provider_account=provider_account)

        assert count_payment_provider_sub_accounts() == 2

    def test_count_filters_by_parent_provider_status_and_active_flag(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        )

        assert count_payment_provider_sub_accounts(
            payment_provider_account=provider_account,
            payment_provider=provider,
            status=SubAccount.Status.SUSPENDED,
            is_active=False,
        ) == 1

    def test_count_by_status_groups_records(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = count_payment_provider_sub_accounts_by_status()

        assert result == {
            SubAccount.Status.PENDING: 2,
            SubAccount.Status.SUSPENDED: 1,
        }

    def test_count_by_status_can_filter_by_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = count_payment_provider_sub_accounts_by_status(
            payment_provider_account=provider_account,
        )

        assert result == {SubAccount.Status.PENDING: 1}

    def test_count_by_status_can_filter_by_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = count_payment_provider_sub_accounts_by_status(
            payment_provider=provider,
        )

        assert result == {
            SubAccount.Status.PENDING: 1,
            SubAccount.Status.SUSPENDED: 1,
        }

    def test_count_by_parent(self, provider_account, make_sub_account):
        make_sub_account(payment_provider_account=provider_account)
        make_sub_account(payment_provider_account=provider_account)

        assert (
            get_payment_provider_sub_account_count_by_parent(
                provider_account,
            )
            == 2
        )

    def test_counts_by_parent(self, provider_account, make_sub_account):
        make_sub_account(payment_provider_account=provider_account)
        make_sub_account(payment_provider_account=provider_account)

        result = get_payment_provider_sub_account_counts_by_parent()

        assert result == {provider_account.pk: 2}

    def test_counts_by_parent_can_filter_by_provider(
        self,
        provider,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(payment_provider_account=provider_account)
        make_sub_account(payment_provider_account=another_provider_account)

        result = get_payment_provider_sub_account_counts_by_parent(
            payment_provider=provider,
        )

        assert result == {
            provider_account.pk: 1,
            another_provider_account.pk: 1,
        }


@pytest.mark.django_db
class TestPaymentProviderSubAccountExportAndUpdateQuerysets:
    def test_export_queryset_returns_all_records_by_default(
        self,
        provider_account,
        make_sub_account,
    ):
        first = make_sub_account(payment_provider_account=provider_account)
        second = make_sub_account(payment_provider_account=provider_account)

        result = get_payment_provider_sub_account_queryset_for_export()

        assert set(result) == {first, second}

    def test_export_queryset_orders_by_parent_name_and_sub_account_name(
        self,
        provider_account,
        make_sub_account,
    ):
        first = make_sub_account(
            payment_provider_account=provider_account,
            name="Zulu",
        )
        second = make_sub_account(
            payment_provider_account=provider_account,
            name="Alpha",
        )

        result = list(get_payment_provider_sub_account_queryset_for_export())

        assert result.index(second) < result.index(first)

    def test_export_queryset_filters_by_parent_and_statuses(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )
        make_sub_account(
            payment_provider_account=another_provider_account,
            status=SubAccount.Status.PENDING,
        )

        result = get_payment_provider_sub_account_queryset_for_export(
            payment_provider_account=provider_account,
            statuses=[SubAccount.Status.PENDING],
        )

        assert list(result) == [expected]

    def test_export_queryset_accepts_single_status_string(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.PENDING,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            status=SubAccount.Status.SUSPENDED,
        )

        result = get_payment_provider_sub_account_queryset_for_export(
            statuses=SubAccount.Status.PENDING,
        )

        assert list(result) == [expected]

    def test_export_queryset_filters_connection_errors(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Connection failed",
        )
        make_sub_account(payment_provider_account=provider_account)

        result = get_payment_provider_sub_account_queryset_for_export(
            with_connection_errors=True,
        )

        assert list(result) == [expected]

    def test_export_queryset_can_exclude_connection_errors(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
        )
        make_sub_account(
            payment_provider_account=provider_account,
            connection_error="Connection failed",
        )

        result = get_payment_provider_sub_account_queryset_for_export(
            with_connection_errors=False,
        )

        assert list(result) == [expected]

    def test_export_queryset_eagerly_loads_related_objects(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(payment_provider_account=provider_account)

        queryset = get_payment_provider_sub_account_queryset_for_export()

        with CaptureQueriesContext(connection) as captured:
            result = list(queryset)
            for item in result:
                _ = item.payment_provider_account.account_name
                _ = item.payment_provider_account.payment_provider.name

        assert len(captured) == 1

    def test_update_queryset_uses_select_for_update_and_related_loading(
        self,
    ):
        queryset = get_payment_provider_sub_account_queryset_for_update()

        assert queryset.query.select_for_update is True
        assert queryset.query.select_related is not False
        assert "payment_provider_account" in queryset.query.select_related

    def test_update_queryset_can_be_evaluated_inside_atomic_block(
        self,
        sub_account,
    ):
        from django.db import transaction

        with transaction.atomic():
            result = get_payment_provider_sub_account_queryset_for_update().get(
                pk=sub_account.pk,
            )

        assert result == sub_account


@pytest.mark.django_db
class TestPaymentProviderSubAccountSelectorEdgeCases:
    def test_empty_database_returns_empty_querysets(self):
        assert not get_payment_provider_sub_account_queryset().exists()
        assert not search_payment_provider_sub_accounts("anything").exists()
        assert not get_active_payment_provider_sub_accounts().exists()
        assert not get_inactive_payment_provider_sub_accounts().exists()
        assert not get_payment_provider_sub_accounts_for_reconciliation().exists()

    def test_negative_limit_returns_empty_recently_created_queryset(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(payment_provider_account=provider_account)

        assert list(
            get_recently_created_payment_provider_sub_accounts(limit=-1)
        ) == []

    def test_zero_limit_returns_empty_recently_changed_queryset(
        self,
        provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            last_status_changed_at=timezone.now(),
        )

        assert list(
            get_recently_status_changed_payment_provider_sub_accounts(
                limit=0,
            )
        ) == []

    def test_search_term_is_trimmed(
        self,
        provider_account,
        make_sub_account,
    ):
        expected = make_sub_account(
            payment_provider_account=provider_account,
            name="Trimmed Search Target",
        )

        result = search_payment_provider_sub_accounts("  Trimmed Search  ")

        assert list(result) == [expected]

    def test_parent_scoped_reference_does_not_match_another_parent(
        self,
        provider_account,
        another_provider_account,
        make_sub_account,
    ):
        make_sub_account(
            payment_provider_account=provider_account,
            reference="parent-reference",
        )

        with pytest.raises(SubAccount.DoesNotExist):
            get_payment_provider_sub_account_by_reference(
                payment_provider_account=another_provider_account,
                reference="parent-reference",
            )

    def test_inactive_parent_selector_exposes_unsupported_ne_lookup(
        self,
        provider,
        organization,
        make_sub_account,
    ):
        inactive_parent = PaymentProviderAccount.objects.create(
            account_name="Inactive Parent",
            account_reference=f"account-{uuid4().hex[:12]}",
            organization=organization,
            payment_provider=provider,
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
        )
        make_sub_account(
            payment_provider_account=inactive_parent,
            is_active=False,
        )

        with pytest.raises(FieldError):
            list(get_payment_provider_sub_accounts_with_inactive_parent())