from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_configuration_log_selector import (
WalletConfigurationLogSelector,
)

@pytest.mark.django_db
class TestWalletConfigurationLogSelector:
@pytest.fixture(autouse=True)
def setup_logs(self):
self.now = timezone.now()

Code
    self.wallet_id = uuid4()
    self.actor_id = uuid4()

    self.security_log = self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.SECURITY,
        configuration_key="wallet.security.pin_required",
        configuration_name="PIN required",
        operation=WalletConfigurationLog.Operation.UPDATED,
        change_scope=WalletConfigurationLog.ChangeScope.WALLET,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
        severity=WalletConfigurationLog.Severity.INFO,
        description="Updated PIN requirement.",
        reason="Security policy update.",
        source="wallet.security",
        correlation_id="correlation-security-001",
        request_id="request-security-001",
        ip_address="192.0.2.10",
        user_agent="Test Browser",
        before_value={"required": False},
        after_value={"required": True},
        changed_fields=["required"],
        metadata={
            "environment": "production",
            "initiated_by": "administrator",
        },
        occurred_at=self.now - timedelta(hours=3),
    )

    self.failed_log = self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.transfer.daily_limit",
        configuration_name="Daily transfer limit",
        operation=WalletConfigurationLog.Operation.UPDATED,
        change_scope=WalletConfigurationLog.ChangeScope.ORGANIZATION,
        outcome=WalletConfigurationLog.Outcome.FAILURE,
        severity=WalletConfigurationLog.Severity.ERROR,
        description="Failed to update transfer limit.",
        reason="Invalid configuration value.",
        source="wallet.limits",
        correlation_id="correlation-limit-001",
        request_id="request-limit-001",
        ip_address="192.0.2.20",
        user_agent="Another Test Browser",
        before_value={"amount": 100000},
        after_value={"amount": 200000},
        changed_fields=["amount"],
        metadata={
            "environment": "staging",
            "error_code": "INVALID_LIMIT",
        },
        occurred_at=self.now - timedelta(hours=2),
    )

    self.denied_log = self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.ACCESS,
        configuration_key="wallet.access.withdrawal_enabled",
        configuration_name="Withdrawal access",
        operation=WalletConfigurationLog.Operation.DISABLED,
        change_scope=WalletConfigurationLog.ChangeScope.PLATFORM,
        outcome=WalletConfigurationLog.Outcome.DENIED,
        severity=WalletConfigurationLog.Severity.WARNING,
        description="Withdrawal access change was denied.",
        reason="Insufficient privileges.",
        source="wallet.access",
        correlation_id="correlation-access-001",
        request_id="request-access-001",
        ip_address="198.51.100.10",
        user_agent="Access Test Browser",
        before_value={"enabled": True},
        after_value={"enabled": False},
        changed_fields=["enabled"],
        metadata={
            "environment": "production",
            "denial_reason": "permission_required",
        },
        occurred_at=self.now - timedelta(hours=1),
    )

    self.pending_log = self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.CURRENCY,
        configuration_key="wallet.currency.default",
        configuration_name="Default currency",
        operation=WalletConfigurationLog.Operation.CREATED,
        change_scope=WalletConfigurationLog.ChangeScope.SYSTEM,
        outcome=WalletConfigurationLog.Outcome.PENDING,
        severity=WalletConfigurationLog.Severity.CRITICAL,
        description="Default currency configuration is pending.",
        reason="Awaiting approval.",
        source="wallet.currency",
        correlation_id="correlation-currency-001",
        request_id="request-currency-001",
        ip_address="203.0.113.10",
        user_agent="Currency Test Browser",
        before_value=None,
        after_value={"currency": "NGN"},
        changed_fields=["currency"],
        metadata={
            "environment": "production",
            "approval_required": True,
        },
        occurred_at=self.now,
    )

@staticmethod
def create_log(**overrides):
    defaults = {
        "configuration_category": (
            WalletConfigurationLog.ConfigurationCategory.GENERAL
        ),
        "configuration_key": "wallet.general.setting",
        "operation": WalletConfigurationLog.Operation.UPDATED,
    }
    defaults.update(overrides)

    return WalletConfigurationLog.objects.create(**defaults)

def ids(self, queryset):
    return set(queryset.values_list("id", flat=True))

def test_base_queryset_returns_optimized_queryset(self):
    queryset = WalletConfigurationLogSelector.base_queryset()

    assert isinstance(queryset, QuerySet)
    assert queryset.model is WalletConfigurationLog
    assert {"wallet", "actor"}.issubset(
        queryset.query.select_related
    )

def test_all_returns_all_logs_in_default_ordering(self):
    queryset = WalletConfigurationLogSelector.all()

    assert isinstance(queryset, QuerySet)
    assert queryset.count() == 4
    assert list(queryset) == [
        self.pending_log,
        self.denied_log,
        self.failed_log,
        self.security_log,
    ]

def test_get_by_id_returns_matching_log(self):
    result = WalletConfigurationLogSelector.get_by_id(
        self.security_log.id
    )

    assert result == self.security_log

def test_get_by_id_accepts_string_uuid(self):
    result = WalletConfigurationLogSelector.get_by_id(
        str(self.security_log.id)
    )

    assert result == self.security_log

def test_get_by_id_returns_none_for_missing_log(self):
    assert (
        WalletConfigurationLogSelector.get_by_id(uuid4())
        is None
    )

def test_filter_applies_orm_filters(self):
    queryset = WalletConfigurationLogSelector.filter(
        configuration_category=(
            WalletConfigurationLog.ConfigurationCategory.SECURITY
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_exclude_excludes_matching_records(self):
    queryset = WalletConfigurationLogSelector.exclude(
        outcome=WalletConfigurationLog.Outcome.SUCCESS
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_search_matches_configuration_key(self):
    queryset = WalletConfigurationLogSelector.search("pin_required")

    assert self.ids(queryset) == {self.security_log.id}

def test_search_matches_configuration_name(self):
    queryset = WalletConfigurationLogSelector.search(
        "daily transfer"
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_search_matches_description(self):
    queryset = WalletConfigurationLogSelector.search(
        "withdrawal access change"
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_search_matches_reason(self):
    queryset = WalletConfigurationLogSelector.search(
        "insufficient privileges"
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_search_matches_source(self):
    queryset = WalletConfigurationLogSelector.search(
        "wallet.currency"
    )

    assert self.ids(queryset) == {self.pending_log.id}

def test_search_matches_correlation_id(self):
    queryset = WalletConfigurationLogSelector.search(
        "correlation-limit-001"
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_search_matches_request_id(self):
    queryset = WalletConfigurationLogSelector.search(
        "request-access-001"
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_search_is_case_insensitive(self):
    queryset = WalletConfigurationLogSelector.search(
        "PIN REQUIRED"
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_search_trims_query_whitespace(self):
    queryset = WalletConfigurationLogSelector.search(
        "  pin_required  "
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_search_returns_empty_queryset_for_blank_query(self):
    for query in ("", " ", "   "):
        queryset = WalletConfigurationLogSelector.search(query)

        assert isinstance(queryset, QuerySet)
        assert queryset.count() == 0

def test_filter_by_wallet(self):
    queryset = WalletConfigurationLogSelector.filter_by_wallet(
        self.wallet_id
    )

    assert queryset.count() == 0

def test_filter_global_returns_logs_without_wallet(self):
    queryset = WalletConfigurationLogSelector.filter_global()

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_actor(self):
    queryset = WalletConfigurationLogSelector.filter_by_actor(
        self.actor_id
    )

    assert queryset.count() == 0

def test_filter_without_actor_returns_logs_without_actor(self):
    queryset = WalletConfigurationLogSelector.filter_without_actor()

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_configuration_category(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_category(
            WalletConfigurationLog.ConfigurationCategory.SECURITY
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_configuration_categories(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_categories(
            [
                WalletConfigurationLog.ConfigurationCategory.SECURITY,
                WalletConfigurationLog.ConfigurationCategory.ACCESS,
            ]
        )
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.denied_log.id,
    }

def test_filter_by_configuration_categories_accepts_tuple(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_categories(
            (
                WalletConfigurationLog.ConfigurationCategory.LIMIT,
                WalletConfigurationLog.ConfigurationCategory.CURRENCY,
            )
        )
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.pending_log.id,
    }

def test_filter_by_configuration_key_exact(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_key(
            "wallet.security.pin_required"
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_configuration_key_partial(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_key(
            "pin_required",
            exact=False,
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_configuration_name_partial_by_default(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_name(
            "transfer"
        )
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_by_configuration_name_exact(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_configuration_name(
            "PIN required",
            exact=True,
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_operation(self):
    queryset = WalletConfigurationLogSelector.filter_by_operation(
        WalletConfigurationLog.Operation.DISABLED
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_by_operations(self):
    queryset = WalletConfigurationLogSelector.filter_by_operations(
        [
            WalletConfigurationLog.Operation.CREATED,
            WalletConfigurationLog.Operation.DISABLED,
        ]
    )

    assert self.ids(queryset) == {
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_operations_accepts_tuple(self):
    queryset = WalletConfigurationLogSelector.filter_by_operations(
        (
            WalletConfigurationLog.Operation.UPDATED,
            WalletConfigurationLog.Operation.CREATED,
        )
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.pending_log.id,
    }

def test_filter_by_change_scope(self):
    queryset = WalletConfigurationLogSelector.filter_by_change_scope(
        WalletConfigurationLog.ChangeScope.ORGANIZATION
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_by_outcome(self):
    queryset = WalletConfigurationLogSelector.filter_by_outcome(
        WalletConfigurationLog.Outcome.DENIED
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_by_outcomes(self):
    queryset = WalletConfigurationLogSelector.filter_by_outcomes(
        [
            WalletConfigurationLog.Outcome.FAILURE,
            WalletConfigurationLog.Outcome.DENIED,
        ]
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.denied_log.id,
    }

def test_filter_by_outcomes_accepts_tuple(self):
    queryset = WalletConfigurationLogSelector.filter_by_outcomes(
        (
            WalletConfigurationLog.Outcome.SUCCESS,
            WalletConfigurationLog.Outcome.PENDING,
        )
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.pending_log.id,
    }

def test_filter_by_severity(self):
    queryset = WalletConfigurationLogSelector.filter_by_severity(
        WalletConfigurationLog.Severity.WARNING
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_by_severities(self):
    queryset = WalletConfigurationLogSelector.filter_by_severities(
        [
            WalletConfigurationLog.Severity.ERROR,
            WalletConfigurationLog.Severity.CRITICAL,
        ]
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.pending_log.id,
    }

def test_filter_by_severities_accepts_tuple(self):
    queryset = WalletConfigurationLogSelector.filter_by_severities(
        (
            WalletConfigurationLog.Severity.INFO,
            WalletConfigurationLog.Severity.WARNING,
        )
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.denied_log.id,
    }

def test_filter_by_source_exact_by_default(self):
    queryset = WalletConfigurationLogSelector.filter_by_source(
        "wallet.security"
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_source_partial(self):
    queryset = WalletConfigurationLogSelector.filter_by_source(
        "wallet.",
        exact=False,
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_correlation_id(self):
    queryset = WalletConfigurationLogSelector.filter_by_correlation_id(
        "correlation-security-001"
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_request_id(self):
    queryset = WalletConfigurationLogSelector.filter_by_request_id(
        "request-limit-001"
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_by_ip_address(self):
    queryset = WalletConfigurationLogSelector.filter_by_ip_address(
        "198.51.100.10"
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_by_user_agent_is_case_insensitive(self):
    queryset = WalletConfigurationLogSelector.filter_by_user_agent(
        "test browser"
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
    }

def test_filter_occurred_between_includes_boundaries(self):
    start = self.now - timedelta(hours=3)
    end = self.now - timedelta(hours=1)

    queryset = WalletConfigurationLogSelector.filter_occurred_between(
        start,
        end,
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
    }

def test_filter_recorded_between(self):
    start = timezone.now() - timedelta(minutes=5)
    end = timezone.now() + timedelta(minutes=5)

    queryset = WalletConfigurationLogSelector.filter_recorded_between(
        start,
        end,
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_occurred_after_includes_boundary(self):
    timestamp = self.now - timedelta(hours=2)

    queryset = WalletConfigurationLogSelector.filter_occurred_after(
        timestamp
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_occurred_before_includes_boundary(self):
    timestamp = self.now - timedelta(hours=2)

    queryset = WalletConfigurationLogSelector.filter_occurred_before(
        timestamp
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
    }

def test_filter_recorded_after(self):
    timestamp = timezone.now() - timedelta(minutes=5)

    queryset = WalletConfigurationLogSelector.filter_recorded_after(
        timestamp
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_recorded_before(self):
    timestamp = timezone.now() + timedelta(minutes=5)

    queryset = WalletConfigurationLogSelector.filter_recorded_before(
        timestamp
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_metadata_key(self):
    queryset = WalletConfigurationLogSelector.filter_by_metadata_key(
        "error_code"
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_by_metadata_value(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_metadata_value(
            "environment",
            "production",
        )
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_metadata_returns_records_containing_all_pairs(self):
    queryset = WalletConfigurationLogSelector.filter_by_metadata(
        {"environment": "production"}
    )

    assert self.ids(queryset) == {
        self.security_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_by_before_value(self):
    queryset = WalletConfigurationLogSelector.filter_by_before_value(
        {"required": False}
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_after_value(self):
    queryset = WalletConfigurationLogSelector.filter_by_after_value(
        {"enabled": False}
    )

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_by_changed_field(self):
    queryset = WalletConfigurationLogSelector.filter_by_changed_field(
        "amount"
    )

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_successful(self):
    queryset = WalletConfigurationLogSelector.filter_successful()

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_failed(self):
    queryset = WalletConfigurationLogSelector.filter_failed()

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_denied(self):
    queryset = WalletConfigurationLogSelector.filter_denied()

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_pending(self):
    queryset = WalletConfigurationLogSelector.filter_pending()

    assert self.ids(queryset) == {self.pending_log.id}

def test_filter_critical(self):
    queryset = WalletConfigurationLogSelector.filter_critical()

    assert self.ids(queryset) == {self.pending_log.id}

def test_filter_errors(self):
    queryset = WalletConfigurationLogSelector.filter_errors()

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_warnings(self):
    queryset = WalletConfigurationLogSelector.filter_warnings()

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_requiring_attention_includes_error_and_critical_severity(
    self,
):
    queryset = (
        WalletConfigurationLogSelector.filter_requiring_attention()
    )

    assert self.ids(queryset) == {
        self.failed_log.id,
        self.denied_log.id,
        self.pending_log.id,
    }

def test_filter_requiring_attention_does_not_duplicate_records(self):
    queryset = (
        WalletConfigurationLogSelector.filter_requiring_attention()
    )

    assert queryset.count() == len(self.ids(queryset))

def test_filter_security_changes(self):
    queryset = WalletConfigurationLogSelector.filter_security_changes()

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_access_changes(self):
    queryset = WalletConfigurationLogSelector.filter_access_changes()

    assert self.ids(queryset) == {self.denied_log.id}

def test_filter_limit_changes(self):
    queryset = WalletConfigurationLogSelector.filter_limit_changes()

    assert self.ids(queryset) == {self.failed_log.id}

def test_filter_currency_changes(self):
    queryset = WalletConfigurationLogSelector.filter_currency_changes()

    assert self.ids(queryset) == {self.pending_log.id}

def test_filter_by_scope_and_wallet_without_wallet_filter(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_scope_and_wallet(
            change_scope=WalletConfigurationLog.ChangeScope.WALLET
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_scope_and_wallet_with_wallet_filter(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_scope_and_wallet(
            change_scope=WalletConfigurationLog.ChangeScope.WALLET,
            wallet_id=self.wallet_id,
        )
    )

    assert queryset.count() == 0

def test_filter_by_target_configuration(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_target_configuration(
            category=(
                WalletConfigurationLog.ConfigurationCategory.SECURITY
            ),
            configuration_key="wallet.security.pin_required",
        )
    )

    assert self.ids(queryset) == {self.security_log.id}

def test_filter_by_target_configuration_requires_both_values(self):
    queryset = (
        WalletConfigurationLogSelector.filter_by_target_configuration(
            category=(
                WalletConfigurationLog.ConfigurationCategory.SECURITY
            ),
            configuration_key="wallet.security.unknown",
        )
    )

    assert queryset.count() == 0

def test_latest_returns_logs_in_descending_occurred_order(self):
    queryset = WalletConfigurationLogSelector.latest()

    assert list(queryset) == [
        self.pending_log,
        self.denied_log,
        self.failed_log,
        self.security_log,
    ]

def test_latest_respects_limit(self):
    queryset = WalletConfigurationLogSelector.latest(limit=2)

    assert list(queryset) == [
        self.pending_log,
        self.denied_log,
    ]

def test_latest_with_zero_limit_returns_empty_queryset(self):
    queryset = WalletConfigurationLogSelector.latest(limit=0)

    assert list(queryset) == []

def test_latest_with_negative_limit_returns_empty_queryset(self):
    queryset = WalletConfigurationLogSelector.latest(limit=-1)

    assert list(queryset) == []

def test_latest_for_wallet_returns_matching_logs(self):
    queryset = WalletConfigurationLogSelector.latest_for_wallet(
        self.wallet_id
    )

    assert queryset.count() == 0

def test_latest_for_wallet_respects_limit(self):
    queryset = WalletConfigurationLogSelector.latest_for_wallet(
        self.wallet_id,
        limit=1,
    )

    assert list(queryset) == []

def test_latest_for_actor_returns_matching_logs(self):
    queryset = WalletConfigurationLogSelector.latest_for_actor(
        self.actor_id
    )

    assert queryset.count() == 0

def test_latest_for_actor_respects_limit(self):
    queryset = WalletConfigurationLogSelector.latest_for_actor(
        self.actor_id,
        limit=1,
    )

    assert list(queryset) == []

def test_latest_for_configuration_returns_matching_logs(self):
    queryset = (
        WalletConfigurationLogSelector.latest_for_configuration(
            "wallet.security.pin_required"
        )
    )

    assert list(queryset) == [self.security_log]

def test_latest_for_configuration_respects_limit(self):
    queryset = (
        WalletConfigurationLogSelector.latest_for_configuration(
            "wallet.security.pin_required",
            limit=0,
        )
    )

    assert list(queryset) == []

def test_latest_by_category_returns_matching_logs(self):
    queryset = WalletConfigurationLogSelector.latest_by_category(
        WalletConfigurationLog.ConfigurationCategory.SECURITY
    )

    assert list(queryset) == [self.security_log]

def test_latest_by_category_respects_limit(self):
    queryset = WalletConfigurationLogSelector.latest_by_category(
        WalletConfigurationLog.ConfigurationCategory.SECURITY,
        limit=0,
    )

    assert list(queryset) == []

def test_count_returns_total_records(self):
    assert WalletConfigurationLogSelector.count() == 4

def test_count_accepts_orm_filters(self):
    assert (
        WalletConfigurationLogSelector.count(
            outcome=WalletConfigurationLog.Outcome.FAILURE
        )
        == 1
    )

def test_count_for_wallet(self):
    assert (
        WalletConfigurationLogSelector.count_for_wallet(
            self.wallet_id
        )
        == 0
    )

def test_count_for_actor(self):
    assert (
        WalletConfigurationLogSelector.count_for_actor(
            self.actor_id
        )
        == 0
    )

def test_count_by_category(self):
    results = list(
        WalletConfigurationLogSelector.count_by_category()
    )

    assert results == [
        {
            "configuration_category": (
                WalletConfigurationLog.ConfigurationCategory.ACCESS
            ),
            "total": 1,
        },
        {
            "configuration_category": (
                WalletConfigurationLog.ConfigurationCategory.CURRENCY
            ),
            "total": 1,
        },
        {
            "configuration_category": (
                WalletConfigurationLog.ConfigurationCategory.LIMIT
            ),
            "total": 1,
        },
        {
            "configuration_category": (
                WalletConfigurationLog.ConfigurationCategory.SECURITY
            ),
            "total": 1,
        },
    ]

def test_count_by_operation(self):
    results = list(
        WalletConfigurationLogSelector.count_by_operation()
    )

    assert results == [
        {
            "operation": WalletConfigurationLog.Operation.CREATED,
            "total": 1,
        },
        {
            "operation": WalletConfigurationLog.Operation.DISABLED,
            "total": 1,
        },
        {
            "operation": WalletConfigurationLog.Operation.UPDATED,
            "total": 2,
        },
    ]

def test_count_by_outcome(self):
    results = list(
        WalletConfigurationLogSelector.count_by_outcome()
    )

    assert results == [
        {
            "outcome": WalletConfigurationLog.Outcome.DENIED,
            "total": 1,
        },
        {
            "outcome": WalletConfigurationLog.Outcome.FAILURE,
            "total": 1,
        },
        {
            "outcome": WalletConfigurationLog.Outcome.PENDING,
            "total": 1,
        },
        {
            "outcome": WalletConfigurationLog.Outcome.SUCCESS,
            "total": 1,
        },
    ]

def test_count_by_severity(self):
    results = list(
        WalletConfigurationLogSelector.count_by_severity()
    )

    assert results == [
        {
            "severity": WalletConfigurationLog.Severity.CRITICAL,
            "total": 1,
        },
        {
            "severity": WalletConfigurationLog.Severity.ERROR,
            "total": 1,
        },
        {
            "severity": WalletConfigurationLog.Severity.INFO,
            "total": 1,
        },
        {
            "severity": WalletConfigurationLog.Severity.WARNING,
            "total": 1,
        },
    ]

def test_exists_for_correlation_id_returns_true_when_present(self):
    assert (
        WalletConfigurationLogSelector.exists_for_correlation_id(
            "correlation-security-001"
        )
        is True
    )

def test_exists_for_correlation_id_returns_false_when_absent(self):
    assert (
        WalletConfigurationLogSelector.exists_for_correlation_id(
            "unknown-correlation"
        )
        is False
    )

def test_exists_for_request_id_returns_true_when_present(self):
    assert (
        WalletConfigurationLogSelector.exists_for_request_id(
            "request-limit-001"
        )
        is True
    )

def test_exists_for_request_id_returns_false_when_absent(self):
    assert (
        WalletConfigurationLogSelector.exists_for_request_id(
            "unknown-request"
        )
        is False
    )

def test_exists_for_configuration_returns_true_when_present(self):
    assert (
        WalletConfigurationLogSelector.exists_for_configuration(
            configuration_category=(
                WalletConfigurationLog.ConfigurationCategory.SECURITY
            ),
            configuration_key="wallet.security.pin_required",
        )
        is True
    )

def test_exists_for_configuration_returns_false_for_wrong_category(
    self,
):
    assert (
        WalletConfigurationLogSelector.exists_for_configuration(
            configuration_category=(
                WalletConfigurationLog.ConfigurationCategory.ACCESS
            ),
            configuration_key="wallet.security.pin_required",
        )
        is False
    )

def test_exists_for_configuration_returns_false_for_unknown_key(self):
    assert (
        WalletConfigurationLogSelector.exists_for_configuration(
            configuration_category=(
                WalletConfigurationLog.ConfigurationCategory.SECURITY
            ),
            configuration_key="wallet.security.unknown",
        )
        is False
    )