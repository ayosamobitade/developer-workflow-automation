from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)
from core.finance.payment_providers.services.provider_routing import (
    payment_provider_priority_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_priority_factory import (
    PaymentProviderPriorityFactory,
    PaymentProviderRoutingRuleFactory,
)


pytestmark = pytest.mark.django_db


def create_priority(**kwargs):
    return PaymentProviderPriorityFactory(**kwargs)


class TestCreatePaymentProviderPriority:
    def test_creates_priority_with_supplied_values(self):
        routing_rule = PaymentProviderRoutingRuleFactory()
        effective_from = timezone.now() + timedelta(days=1)
        effective_until = effective_from + timedelta(days=7)

        priority = service.create_payment_provider_priority(
            routing_configuration=routing_rule.routing_configuration,
            routing_rule=routing_rule,
            priority=25,
            is_enabled=False,
            effective_from=effective_from,
            effective_until=effective_until,
            reason="Preferred provider for this rule",
            metadata={"source": "admin"},
        )

        assert priority.pk is not None
        assert priority.routing_configuration_id == (
            routing_rule.routing_configuration_id
        )
        assert priority.routing_rule_id == routing_rule.pk
        assert priority.priority == 25
        assert priority.is_enabled is False
        assert priority.effective_from == effective_from
        assert priority.effective_until == effective_until
        assert priority.reason == "Preferred provider for this rule"
        assert priority.metadata == {"source": "admin"}

    def test_uses_default_values(self):
        routing_rule = PaymentProviderRoutingRuleFactory()

        priority = service.create_payment_provider_priority(
            routing_configuration=routing_rule.routing_configuration,
            routing_rule=routing_rule,
        )

        assert priority.priority == 100
        assert priority.is_enabled is True
        assert priority.effective_from is None
        assert priority.effective_until is None
        assert priority.reason == ""
        assert priority.metadata == {}

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        routing_rule = PaymentProviderRoutingRuleFactory()

        priority = service.create_payment_provider_priority(
            routing_configuration=routing_rule.routing_configuration,
            routing_rule=routing_rule,
            metadata=None,
        )

        assert priority.metadata == {}

    def test_rejects_rule_from_another_configuration(self):
        first_rule = PaymentProviderRoutingRuleFactory()
        second_rule = PaymentProviderRoutingRuleFactory()

        with pytest.raises(ValidationError):
            service.create_payment_provider_priority(
                routing_configuration=first_rule.routing_configuration,
                routing_rule=second_rule,
            )

    def test_rejects_invalid_effective_period(self):
        routing_rule = PaymentProviderRoutingRuleFactory()
        effective_from = timezone.now()
        effective_until = effective_from - timedelta(seconds=1)

        with pytest.raises(ValidationError):
            service.create_payment_provider_priority(
                routing_configuration=routing_rule.routing_configuration,
                routing_rule=routing_rule,
                effective_from=effective_from,
                effective_until=effective_until,
            )

    def test_rejects_non_dictionary_metadata(self):
        routing_rule = PaymentProviderRoutingRuleFactory()

        with pytest.raises(ValidationError):
            service.create_payment_provider_priority(
                routing_configuration=routing_rule.routing_configuration,
                routing_rule=routing_rule,
                metadata=["invalid"],
            )


class TestUpdatePaymentProviderPriority:
    def test_updates_all_supplied_fields(self):
        priority = create_priority()
        new_configuration = priority.routing_configuration
        new_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=new_configuration,
        )
        effective_from = timezone.now() - timedelta(days=1)
        effective_until = timezone.now() + timedelta(days=5)

        updated = service.update_payment_provider_priority(
            priority.pk,
            routing_configuration=new_configuration,
            routing_rule=new_rule,
            priority=15,
            is_enabled=False,
            effective_from=effective_from,
            effective_until=effective_until,
            reason="Updated reason",
            metadata={"updated": True},
        )

        assert updated.pk == priority.pk
        assert updated.routing_configuration_id == new_configuration.pk
        assert updated.routing_rule_id == new_rule.pk
        assert updated.priority == 15
        assert updated.is_enabled is False
        assert updated.effective_from == effective_from
        assert updated.effective_until == effective_until
        assert updated.reason == "Updated reason"
        assert updated.metadata == {"updated": True}

    def test_leaves_unsupplied_fields_unchanged(self):
        priority = create_priority(
            priority=30,
            is_enabled=False,
            reason="Original reason",
            metadata={"original": True},
        )

        updated = service.update_payment_provider_priority(
            priority.pk,
            priority=20,
        )

        assert updated.priority == 20
        assert updated.is_enabled is False
        assert updated.reason == "Original reason"
        assert updated.metadata == {"original": True}

    def test_empty_metadata_clears_existing_metadata(self):
        priority = create_priority(metadata={"source": "admin"})

        updated = service.update_payment_provider_priority(
            priority.pk,
            metadata={},
        )

        assert updated.metadata == {}

    def test_normalizes_reason_when_updated(self):
        priority = create_priority()

        updated = service.update_payment_provider_priority(
            priority.pk,
            reason="  Updated reason  ",
        )

        assert updated.reason == "Updated reason"

    def test_rejects_invalid_updated_effective_period(self):
        priority = create_priority()
        effective_from = timezone.now()
        effective_until = effective_from - timedelta(seconds=1)

        with pytest.raises(ValidationError):
            service.update_payment_provider_priority(
                priority.pk,
                effective_from=effective_from,
                effective_until=effective_until,
            )

    def test_rejects_rule_from_different_configuration(self):
        priority = create_priority()
        other_rule = PaymentProviderRoutingRuleFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_priority(
                priority.pk,
                routing_rule=other_rule,
            )

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.update_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001",
                priority=10,
            )


class TestDeletePaymentProviderPriority:
    def test_deletes_existing_priority_and_returns_true(self):
        priority = create_priority()
        priority_id = priority.pk

        result = service.delete_payment_provider_priority(priority_id)

        assert result is True
        assert not PaymentProviderPriority.objects.filter(
            pk=priority_id
        ).exists()

    def test_returns_false_for_unknown_id(self):
        result = service.delete_payment_provider_priority(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is False


class TestEnableAndDisablePaymentProviderPriority:
    def test_enables_disabled_priority(self):
        priority = create_priority(is_enabled=False)

        updated = service.enable_payment_provider_priority(priority.pk)

        assert updated.is_enabled is True
        priority.refresh_from_db()
        assert priority.is_enabled is True

    def test_enable_is_idempotent_for_enabled_priority(self):
        priority = create_priority(is_enabled=True)
        original_updated_at = priority.updated_at

        updated = service.enable_payment_provider_priority(priority.pk)

        assert updated.is_enabled is True
        assert updated.updated_at == original_updated_at

    def test_disables_enabled_priority(self):
        priority = create_priority(is_enabled=True)

        updated = service.disable_payment_provider_priority(priority.pk)

        assert updated.is_enabled is False
        priority.refresh_from_db()
        assert priority.is_enabled is False

    def test_disable_is_idempotent_for_disabled_priority(self):
        priority = create_priority(is_enabled=False)
        original_updated_at = priority.updated_at

        updated = service.disable_payment_provider_priority(priority.pk)

        assert updated.is_enabled is False
        assert updated.updated_at == original_updated_at

    def test_enable_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.enable_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_disable_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.disable_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001"
            )


class TestSetPaymentProviderPriority:
    def test_changes_priority(self):
        priority = create_priority(priority=100)

        updated = service.set_payment_provider_priority(
            priority.pk,
            20,
        )

        assert updated.priority == 20
        priority.refresh_from_db()
        assert priority.priority == 20

    def test_allows_zero_priority(self):
        priority = create_priority(priority=100)

        updated = service.set_payment_provider_priority(
            priority.pk,
            0,
        )

        assert updated.priority == 0

    def test_rejects_negative_priority(self):
        priority = create_priority(priority=100)

        with pytest.raises(ValidationError):
            service.set_payment_provider_priority(
                priority.pk,
                -1,
            )

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.set_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001",
                10,
            )


class TestSchedulePaymentProviderPriority:
    def test_schedules_priority_with_start_and_end(self):
        priority = create_priority()
        effective_from = timezone.now() + timedelta(days=1)
        effective_until = effective_from + timedelta(days=5)

        updated = service.schedule_payment_provider_priority(
            priority.pk,
            effective_from=effective_from,
            effective_until=effective_until,
        )

        assert updated.effective_from == effective_from
        assert updated.effective_until == effective_until

    def test_schedules_priority_without_end_boundary(self):
        priority = create_priority()
        effective_from = timezone.now() + timedelta(days=1)

        updated = service.schedule_payment_provider_priority(
            priority.pk,
            effective_from=effective_from,
        )

        assert updated.effective_from == effective_from
        assert updated.effective_until is None

    def test_rejects_end_boundary_before_start(self):
        priority = create_priority()
        effective_from = timezone.now() + timedelta(days=2)
        effective_until = effective_from - timedelta(days=1)

        with pytest.raises(ValidationError):
            service.schedule_payment_provider_priority(
                priority.pk,
                effective_from=effective_from,
                effective_until=effective_until,
            )

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.schedule_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001",
                effective_from=timezone.now(),
            )


class TestExpirePaymentProviderPriority:
    def test_expires_priority_at_supplied_time(self):
        priority = create_priority()
        effective_until = timezone.now() - timedelta(minutes=1)

        updated = service.expire_payment_provider_priority(
            priority.pk,
            effective_until=effective_until,
        )

        assert updated.effective_until == effective_until

    def test_uses_current_time_when_no_boundary_is_supplied(self):
        priority = create_priority()

        with patch(
            "core.finance.payment_providers.services.provider_routing."
            "payment_provider_priority_service.timezone.now"
        ) as mocked_now:
            expiration_time = timezone.now()
            mocked_now.return_value = expiration_time

            updated = service.expire_payment_provider_priority(
                priority.pk,
            )

        assert updated.effective_until == expiration_time

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.expire_payment_provider_priority(
                "00000000-0000-0000-0000-000000000001",
            )


class TestClearPaymentProviderPrioritySchedule:
    def test_clears_both_effective_boundaries(self):
        priority = create_priority(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )

        updated = service.clear_payment_provider_priority_schedule(
            priority.pk,
        )

        assert updated.effective_from is None
        assert updated.effective_until is None

        priority.refresh_from_db()
        assert priority.effective_from is None
        assert priority.effective_until is None

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentProviderPriority.DoesNotExist):
            service.clear_payment_provider_priority_schedule(
                "00000000-0000-0000-0000-000000000001"
            )


class TestGetOrCreatePaymentProviderPriority:
    def test_creates_priority_when_one_does_not_exist(self):
        routing_rule = PaymentProviderRoutingRuleFactory()

        priority, created = service.get_or_create_payment_provider_priority(
            routing_configuration=routing_rule.routing_configuration,
            routing_rule=routing_rule,
            defaults={
                "priority": 25,
                "is_enabled": False,
                "reason": "Created through get-or-create",
                "metadata": {"source": "test"},
            },
        )

        assert created is True
        assert priority.routing_configuration_id == (
            routing_rule.routing_configuration_id
        )
        assert priority.routing_rule_id == routing_rule.pk
        assert priority.priority == 25
        assert priority.is_enabled is False
        assert priority.reason == "Created through get-or-create"
        assert priority.metadata == {"source": "test"}

    def test_returns_existing_priority_without_creating_another(self):
        existing = create_priority()

        priority, created = service.get_or_create_payment_provider_priority(
            routing_configuration=existing.routing_configuration,
            routing_rule=existing.routing_rule,
            defaults={"priority": 10},
        )

        assert created is False
        assert priority.pk == existing.pk
        assert priority.priority == existing.priority
        assert PaymentProviderPriority.objects.filter(
            routing_configuration=existing.routing_configuration,
            routing_rule=existing.routing_rule,
        ).count() == 1

    def test_defaults_cannot_override_relationship_arguments(self):
        routing_rule = PaymentProviderRoutingRuleFactory()
        other_rule = PaymentProviderRoutingRuleFactory()

        priority, created = service.get_or_create_payment_provider_priority(
            routing_configuration=routing_rule.routing_configuration,
            routing_rule=routing_rule,
            defaults={
                "routing_configuration": other_rule.routing_configuration,
                "routing_rule": other_rule,
                "priority": 40,
            },
        )

        assert created is True
        assert priority.routing_configuration_id == (
            routing_rule.routing_configuration_id
        )
        assert priority.routing_rule_id == routing_rule.pk

    def test_rule_helper_uses_configuration_from_rule(self):
        routing_rule = PaymentProviderRoutingRuleFactory()

        priority, created = (
            service.get_or_create_payment_provider_priority_for_rule(
                routing_rule,
                priority=35,
                is_enabled=False,
                reason="Rule-specific override",
                metadata={"created_by": "test"},
            )
        )

        assert created is True
        assert priority.routing_configuration_id == (
            routing_rule.routing_configuration_id
        )
        assert priority.routing_rule_id == routing_rule.pk
        assert priority.priority == 35
        assert priority.is_enabled is False
        assert priority.reason == "Rule-specific override"
        assert priority.metadata == {"created_by": "test"}

    def test_rule_helper_returns_existing_priority(self):
        existing = create_priority()

        priority, created = (
            service.get_or_create_payment_provider_priority_for_rule(
                existing.routing_rule,
                priority=10,
            )
        )

        assert created is False
        assert priority.pk == existing.pk
        assert priority.priority == existing.priority


class TestListAndRetrievePaymentProviderPriorities:
    def test_lists_priorities_without_filters(self):
        first = create_priority()
        second = create_priority()

        results = service.list_payment_provider_priorities()

        assert first in results
        assert second in results

    def test_lists_priorities_using_supported_filters(self):
        first = create_priority(
            priority=10,
            is_enabled=True,
            reason="Preferred provider",
            metadata={"category": "primary"},
        )
        second = create_priority(
            priority=50,
            is_enabled=False,
            reason="Fallback provider",
            metadata={"category": "fallback"},
        )

        results = service.list_payment_provider_priorities(
            routing_configuration_id=first.routing_configuration_id,
            routing_rule_id=first.routing_rule_id,
            provider_id=first.routing_configuration.provider_id,
            environment=first.routing_configuration.environment,
            routing_strategy=first.routing_configuration.routing_strategy,
            is_enabled=True,
            priority=10,
            min_priority=5,
            max_priority=15,
            search="Preferred",
            metadata_filters={"category": "primary"},
        )

        assert list(results) == [first]
        assert second not in results

    def test_lists_priorities_using_effective_date_filter(self):
        now = timezone.now()
        effective = create_priority(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        upcoming = create_priority(
            effective_from=now + timedelta(days=1),
        )
        expired = create_priority(
            effective_until=now - timedelta(days=1),
        )

        results = service.list_payment_provider_priorities(
            effective_at=now,
        )

        assert effective in results
        assert upcoming not in results
        assert expired not in results

    def test_supports_custom_ordering(self):
        first = create_priority(priority=30)
        second = create_priority(priority=10)

        results = service.list_payment_provider_priorities(
            ordering=("-priority",),
        )

        result_ids = list(results.values_list("pk", flat=True))
        assert result_ids.index(first.pk) < result_ids.index(second.pk)

    def test_retrieves_priority_by_id(self):
        priority = create_priority()

        result = service.get_payment_provider_priority(priority.pk)

        assert result.pk == priority.pk

    def test_returns_none_for_unknown_id(self):
        result = service.get_payment_provider_priority(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_retrieves_priority_for_configuration_and_rule(self):
        priority = create_priority()

        result = service.get_payment_provider_priority_for_configuration_and_rule(
            priority.routing_configuration_id,
            priority.routing_rule_id,
        )

        assert result.pk == priority.pk

    def test_returns_none_when_configuration_and_rule_do_not_match(self):
        priority = create_priority()
        other_rule = PaymentProviderRoutingRuleFactory()

        result = service.get_payment_provider_priority_for_configuration_and_rule(
            priority.routing_configuration_id,
            other_rule.pk,
        )

        assert result is None


class TestPriorityCollectionServices:
    def test_gets_priorities_for_configuration(self):
        priority = create_priority()
        disabled = create_priority(
            routing_configuration=priority.routing_configuration,
            is_enabled=False,
        )

        results = service.get_payment_provider_priorities_for_configuration_service(
            priority.routing_configuration_id,
        )

        assert priority in results
        assert disabled in results

    def test_filters_configuration_priorities_by_enabled_state(self):
        priority = create_priority()
        disabled = create_priority(
            routing_configuration=priority.routing_configuration,
            is_enabled=False,
        )

        results = service.get_payment_provider_priorities_for_configuration_service(
            priority.routing_configuration_id,
            is_enabled=True,
        )

        assert priority in results
        assert disabled not in results

    def test_gets_priorities_for_rule(self):
        priority = create_priority()
        results = service.get_payment_provider_priorities_for_rule_service(
            priority.routing_rule_id,
        )

        assert priority in results

    def test_filters_rule_priorities_by_enabled_state(self):
        priority = create_priority(is_enabled=True)
        disabled = create_priority(
            routing_configuration=priority.routing_configuration,
            is_enabled=False,
        )

        results = service.get_payment_provider_priorities_for_rule_service(
            priority.routing_rule_id,
            is_enabled=True,
        )

        assert priority in results
        assert disabled not in results

    def test_gets_priorities_for_provider(self):
        priority = create_priority()

        results = service.get_payment_provider_priorities_for_provider_service(
            priority.routing_configuration.provider_id,
        )

        assert priority in results

    def test_filters_provider_priorities_by_environment(self):
        priority = create_priority()
        other_environment_configuration = (
            type(priority.routing_configuration).objects.create(
                provider=priority.routing_configuration.provider,
                environment=(
                    "TEST"
                    if priority.routing_configuration.environment != "TEST"
                    else "LIVE"
                ),
                routing_strategy=priority.routing_configuration.routing_strategy,
                is_enabled=True,
                priority=priority.routing_configuration.priority,
                weight=priority.routing_configuration.weight,
                request_timeout_seconds=(
                    priority.routing_configuration.request_timeout_seconds
                ),
                max_retry_attempts=(
                    priority.routing_configuration.max_retry_attempts
                ),
                retry_delay_seconds=(
                    priority.routing_configuration.retry_delay_seconds
                ),
                is_failover_enabled=(
                    priority.routing_configuration.is_failover_enabled
                ),
                min_health_score=(
                    priority.routing_configuration.min_health_score
                ),
                metadata={},
            )
        )
        other_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=other_environment_configuration,
        )
        other_priority = create_priority(
            routing_configuration=other_environment_configuration,
            routing_rule=other_rule,
        )

        results = service.get_payment_provider_priorities_for_provider_service(
            priority.routing_configuration.provider_id,
            environment=priority.routing_configuration.environment,
        )

        assert priority in results
        assert other_priority not in results

    def test_gets_enabled_priorities(self):
        enabled = create_priority(is_enabled=True)
        disabled = create_priority(
            routing_configuration=enabled.routing_configuration,
            is_enabled=False,
        )

        results = service.get_enabled_payment_provider_priorities_service(
            routing_configuration_id=enabled.routing_configuration_id,
        )

        assert enabled in results
        assert disabled not in results

    def test_gets_disabled_priorities(self):
        enabled = create_priority(is_enabled=True)
        disabled = create_priority(
            routing_configuration=enabled.routing_configuration,
            is_enabled=False,
        )

        results = service.get_disabled_payment_provider_priorities_service(
            routing_configuration_id=enabled.routing_configuration_id,
        )

        assert disabled in results
        assert enabled not in results

    def test_gets_effective_priorities(self):
        now = timezone.now()
        effective = create_priority(
            is_enabled=True,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        upcoming = create_priority(
            routing_configuration=effective.routing_configuration,
            is_enabled=True,
            effective_from=now + timedelta(days=1),
        )
        disabled = create_priority(
            routing_configuration=effective.routing_configuration,
            is_enabled=False,
        )

        results = service.get_effective_payment_provider_priorities_service(
            at=now,
            routing_configuration_id=effective.routing_configuration_id,
        )

        assert effective in results
        assert upcoming not in results
        assert disabled not in results

    def test_gets_upcoming_priorities(self):
        now = timezone.now()
        upcoming = create_priority(
            effective_from=now + timedelta(days=1),
        )
        create_priority(
            routing_configuration=upcoming.routing_configuration,
            effective_from=now - timedelta(days=1),
        )

        results = service.get_upcoming_payment_provider_priorities_service(
            at=now,
            routing_configuration_id=upcoming.routing_configuration_id,
        )

        assert upcoming in results
        assert results.count() == 1

    def test_gets_expired_priorities(self):
        now = timezone.now()
        expired = create_priority(
            effective_until=now - timedelta(days=1),
        )
        create_priority(
            routing_configuration=expired.routing_configuration,
            effective_until=now + timedelta(days=1),
        )

        results = service.get_expired_payment_provider_priorities_service(
            at=now,
            routing_configuration_id=expired.routing_configuration_id,
        )

        assert expired in results
        assert results.count() == 1

    def test_gets_priorities_requiring_attention(self):
        now = timezone.now()
        upcoming = create_priority(
            effective_from=now + timedelta(days=1),
        )
        expired = create_priority(
            routing_configuration=upcoming.routing_configuration,
            effective_until=now - timedelta(days=1),
        )
        effective = create_priority(
            routing_configuration=upcoming.routing_configuration,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        disabled = create_priority(
            routing_configuration=upcoming.routing_configuration,
            is_enabled=False,
            effective_from=now + timedelta(days=1),
        )

        results = service.get_payment_provider_priorities_requiring_attention_service(
            at=now,
            routing_configuration_id=upcoming.routing_configuration_id,
        )

        assert upcoming in results
        assert expired in results
        assert effective not in results
        assert disabled not in results


class TestPriorityPrecedenceServices:
    def test_gets_highest_precedence_override(self):
        configuration = create_priority().routing_configuration
        lower_precedence = create_priority(
            routing_configuration=configuration,
            priority=50,
        )
        higher_precedence = create_priority(
            routing_configuration=configuration,
            priority=10,
        )

        result = service.get_highest_priority_payment_provider_override_service(
            configuration.pk,
        )

        assert result.pk == higher_precedence.pk
        assert result.pk != lower_precedence.pk

    def test_highest_precedence_can_be_limited_to_rule(self):
        configuration = create_priority().routing_configuration
        first_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration,
        )
        second_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration,
        )
        first_priority = create_priority(
            routing_configuration=configuration,
            routing_rule=first_rule,
            priority=20,
        )
        create_priority(
            routing_configuration=configuration,
            routing_rule=second_rule,
            priority=5,
        )

        result = service.get_highest_priority_payment_provider_override_service(
            configuration.pk,
            routing_rule_id=first_rule.pk,
        )

        assert result.pk == first_priority.pk

    def test_ignores_disabled_overrides_when_getting_highest_precedence(self):
        configuration = create_priority().routing_configuration
        disabled = create_priority(
            routing_configuration=configuration,
            is_enabled=False,
            priority=1,
        )
        enabled = create_priority(
            routing_configuration=configuration,
            is_enabled=True,
            priority=20,
        )

        result = service.get_highest_priority_payment_provider_override_service(
            configuration.pk,
        )

        assert result.pk == enabled.pk
        assert result.pk != disabled.pk

    def test_gets_lowest_precedence_override(self):
        configuration = create_priority().routing_configuration
        highest_precedence = create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        lowest_precedence = create_priority(
            routing_configuration=configuration,
            priority=90,
        )

        result = service.get_lowest_priority_payment_provider_override_service(
            configuration.pk,
        )

        assert result.pk == lowest_precedence.pk
        assert result.pk != highest_precedence.pk

    def test_returns_none_when_no_enabled_override_exists(self):
        priority = create_priority(is_enabled=False)

        result = service.get_highest_priority_payment_provider_override_service(
            priority.routing_configuration_id,
        )

        assert result is None

    def test_returns_none_for_lowest_precedence_when_no_enabled_override_exists(self):
        priority = create_priority(is_enabled=False)

        result = service.get_lowest_priority_payment_provider_override_service(
            priority.routing_configuration_id,
        )

        assert result is None


class TestPriorityRangeAndMetadataServices:
    def test_gets_priorities_in_inclusive_range(self):
        configuration = create_priority().routing_configuration
        lower = create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        included_minimum = create_priority(
            routing_configuration=configuration,
            priority=20,
        )
        included_maximum = create_priority(
            routing_configuration=configuration,
            priority=30,
        )
        higher = create_priority(
            routing_configuration=configuration,
            priority=40,
        )

        results = service.get_payment_provider_priorities_by_priority_range_service(
            20,
            30,
            routing_configuration_id=configuration.pk,
        )

        assert included_minimum in results
        assert included_maximum in results
        assert lower not in results
        assert higher not in results

    def test_priority_range_can_filter_enabled_state(self):
        configuration = create_priority().routing_configuration
        enabled = create_priority(
            routing_configuration=configuration,
            priority=20,
            is_enabled=True,
        )
        disabled = create_priority(
            routing_configuration=configuration,
            priority=25,
            is_enabled=False,
        )

        results = service.get_payment_provider_priorities_by_priority_range_service(
            10,
            30,
            routing_configuration_id=configuration.pk,
            is_enabled=True,
        )

        assert enabled in results
        assert disabled not in results

    def test_rejects_reversed_priority_range(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_priorities_by_priority_range_service(
                30,
                10,
            )

    def test_gets_priorities_matching_metadata_value(self):
        configuration = create_priority().routing_configuration
        matching = create_priority(
            routing_configuration=configuration,
            metadata={"category": "primary"},
        )
        non_matching = create_priority(
            routing_configuration=configuration,
            metadata={"category": "fallback"},
        )

        results = service.get_payment_provider_priority_metadata_value_service(
            "category",
            "primary",
            routing_configuration_id=configuration.pk,
        )

        assert matching in results
        assert non_matching not in results


class TestPriorityCountAndExistenceServices:
    def test_counts_all_priorities(self):
        first = create_priority()
        second = create_priority(
            routing_configuration=first.routing_configuration,
        )

        result = service.count_payment_provider_priorities(
            routing_configuration_id=first.routing_configuration_id,
        )

        assert result == 2
        assert second in PaymentProviderPriority.objects.filter(
            routing_configuration_id=first.routing_configuration_id
        )

    def test_counts_priorities_using_enabled_filter(self):
        enabled = create_priority(is_enabled=True)
        create_priority(
            routing_configuration=enabled.routing_configuration,
            is_enabled=False,
        )

        result = service.count_payment_provider_priorities(
            routing_configuration_id=enabled.routing_configuration_id,
            is_enabled=True,
        )

        assert result == 1

    def test_counts_priorities_effective_at_supplied_time(self):
        now = timezone.now()
        effective = create_priority(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_priority(
            routing_configuration=effective.routing_configuration,
            effective_from=now + timedelta(days=1),
        )

        result = service.count_payment_provider_priorities(
            routing_configuration_id=effective.routing_configuration_id,
            effective_at=now,
        )

        assert result == 1

    def test_exists_returns_true_for_matching_priority(self):
        priority = create_priority()

        result = service.payment_provider_priority_exists_service(
            routing_configuration_id=priority.routing_configuration_id,
            routing_rule_id=priority.routing_rule_id,
        )

        assert result is True

    def test_exists_returns_false_when_no_priority_matches(self):
        result = service.payment_provider_priority_exists_service(
            routing_configuration_id="00000000-0000-0000-0000-000000000001",
        )

        assert result is False


class TestPriorityProjectionAndStatisticsServices:
    def test_gets_priority_ids(self):
        priority = create_priority()

        result = service.get_payment_provider_priority_ids_service(
            routing_configuration_id=priority.routing_configuration_id,
        )

        assert list(result) == [priority.pk]

    def test_gets_priority_ids_filtered_by_rule_and_enabled_state(self):
        priority = create_priority(is_enabled=True)
        create_priority(
            routing_configuration=priority.routing_configuration,
            is_enabled=False,
        )

        result = service.get_payment_provider_priority_ids_service(
            routing_configuration_id=priority.routing_configuration_id,
            routing_rule_id=priority.routing_rule_id,
            is_enabled=True,
        )

        assert list(result) == [priority.pk]

    def test_gets_selected_priority_values(self):
        priority = create_priority()

        result = service.get_payment_provider_priority_values_service(
            routing_configuration_id=priority.routing_configuration_id,
        )

        values = list(result)

        assert len(values) == 1
        assert values[0]["id"] == priority.pk
        assert values[0]["routing_configuration_id"] == (
            priority.routing_configuration_id
        )
        assert values[0]["routing_rule_id"] == priority.routing_rule_id
        assert values[0]["priority"] == priority.priority
        assert values[0]["is_enabled"] == priority.is_enabled
        assert "effective_from" in values[0]
        assert "effective_until" in values[0]
        assert "created_at" in values[0]

    def test_returns_priority_statistics(self):
        now = timezone.now()
        configuration = create_priority().routing_configuration

        create_priority(
            routing_configuration=configuration,
            is_enabled=True,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=False,
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=True,
            effective_from=now + timedelta(days=1),
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=True,
            effective_until=now - timedelta(days=1),
        )

        statistics = service.get_payment_provider_priority_statistics_service(
            routing_configuration_id=configuration.pk,
        )

        assert statistics == {
            "total": 4,
            "enabled": 3,
            "disabled": 1,
            "effective": 1,
            "upcoming": 1,
            "expired": 1,
        }

    def test_statistics_can_be_filtered_by_provider(self):
        priority = create_priority()
        other_priority = create_priority()

        statistics = service.get_payment_provider_priority_statistics_service(
            provider_id=priority.routing_configuration.provider_id,
        )

        assert statistics["total"] == 1
        assert statistics["total"] != 2
        assert other_priority.routing_configuration.provider_id != (
            priority.routing_configuration.provider_id
        )