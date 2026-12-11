from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)
from core.finance.payment_providers.tests.factories.payment_provider_priority_factory import (
    PaymentProviderPriorityFactory,
)
from core.finance.payment_providers.tests.factories.provider_configuration.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)
from core.finance.payment_providers.tests.factories.provider_routing.payment_provider_priority_factory import (
    PaymentProviderRoutingRuleFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderPriorityFactory:
    def test_factory_creates_valid_priority(self):
        priority = PaymentProviderPriorityFactory()

        assert isinstance(priority, PaymentProviderPriority)
        assert priority.pk is not None
        assert priority.routing_configuration_id is not None
        assert priority.routing_rule_id is not None
        assert priority.routing_rule.routing_configuration_id == (
            priority.routing_configuration_id
        )
        assert priority.priority == 100
        assert priority.is_enabled is True
        assert priority.effective_from is None
        assert priority.effective_until is None
        assert priority.metadata == {}

    def test_factory_creates_unique_instances(self):
        first = PaymentProviderPriorityFactory()
        second = PaymentProviderPriorityFactory()

        assert first.pk != second.pk
        assert first.routing_rule_id != second.routing_rule_id

    def test_factory_traits(self):
        disabled = PaymentProviderPriorityFactory(disabled=True)
        high_priority = PaymentProviderPriorityFactory(high_priority=True)
        low_priority = PaymentProviderPriorityFactory(low_priority=True)
        no_reason = PaymentProviderPriorityFactory(no_reason=True)
        with_metadata = PaymentProviderPriorityFactory(with_metadata=True)

        assert disabled.is_enabled is False
        assert high_priority.priority == 10
        assert low_priority.priority == 500
        assert no_reason.reason == ""
        assert with_metadata.metadata == {
            "source": "automated",
            "campaign": "priority-routing",
        }


class TestPaymentProviderPriorityModel:
    def test_creates_with_default_values(self):
        priority = PaymentProviderPriorityFactory()

        assert priority.priority == 100
        assert priority.is_enabled is True
        assert priority.effective_from is None
        assert priority.effective_until is None
        assert priority.reason
        assert priority.metadata == {}
        assert priority.created_at is not None
        assert priority.updated_at is not None

    def test_uses_uuid_primary_key(self):
        priority = PaymentProviderPriorityFactory()

        assert priority.pk is not None
        assert priority.pk.version == 4

    def test_string_representation(self):
        priority = PaymentProviderPriorityFactory()

        assert str(priority) == (
            f"{priority.routing_configuration.provider.name} - "
            f"{priority.routing_rule.name} "
            f"(Priority: {priority.priority})"
        )

    def test_related_name_priority_overrides(self):
        priority = PaymentProviderPriorityFactory()

        assert priority in (
            priority.routing_configuration.priority_overrides.all()
        )

    def test_related_name_provider_priorities(self):
        priority = PaymentProviderPriorityFactory()

        assert priority in priority.routing_rule.provider_priorities.all()

    def test_save_strips_reason_whitespace(self):
        priority = PaymentProviderPriorityFactory.build(
            reason="  Manual routing preference  "
        )
        priority.save()

        priority.refresh_from_db()

        assert priority.reason == "Manual routing preference"

    def test_clean_normalizes_none_metadata_to_empty_dict(self):
        priority = PaymentProviderPriorityFactory.build(metadata=None)

        priority.full_clean()

        assert priority.metadata == {}

    def test_clean_rejects_non_dictionary_metadata(self):
        priority = PaymentProviderPriorityFactory.build(
            metadata=["invalid", "metadata"]
        )

        with pytest.raises(ValidationError) as exc_info:
            priority.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_save_rejects_non_dictionary_metadata(self):
        priority = PaymentProviderPriorityFactory.build(
            metadata="invalid"
        )

        with pytest.raises(ValidationError) as exc_info:
            priority.save()

        assert "metadata" in exc_info.value.message_dict
        assert not PaymentProviderPriority.objects.filter(
            pk=priority.pk
        ).exists()

    def test_clean_rejects_end_time_equal_to_start_time(self):
        start = timezone.now()
        priority = PaymentProviderPriorityFactory.build(
            effective_from=start,
            effective_until=start,
        )

        with pytest.raises(ValidationError) as exc_info:
            priority.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_clean_rejects_end_time_before_start_time(self):
        start = timezone.now()
        priority = PaymentProviderPriorityFactory.build(
            effective_from=start,
            effective_until=start - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            priority.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_clean_accepts_valid_effective_period(self):
        start = timezone.now()
        priority = PaymentProviderPriorityFactory.build(
            effective_from=start,
            effective_until=start + timedelta(days=1),
        )

        priority.full_clean()

        assert priority.effective_from == start
        assert priority.effective_until == start + timedelta(days=1)

    def test_clean_rejects_rule_from_different_configuration(self):
        priority = PaymentProviderPriorityFactory.build()
        other_configuration = PaymentProviderRoutingConfigurationFactory()
        other_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=other_configuration
        )
        priority.routing_rule = other_rule

        with pytest.raises(ValidationError) as exc_info:
            priority.full_clean()

        assert "routing_rule" in exc_info.value.message_dict

    def test_save_rejects_rule_from_different_configuration(self):
        priority = PaymentProviderPriorityFactory.build()
        other_configuration = PaymentProviderRoutingConfigurationFactory()
        priority.routing_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=other_configuration
        )

        with pytest.raises(ValidationError) as exc_info:
            priority.save()

        assert "routing_rule" in exc_info.value.message_dict

    def test_is_effective_when_enabled_without_date_restrictions(self):
        priority = PaymentProviderPriorityFactory()

        assert priority.is_effective is True

    def test_is_not_effective_when_disabled(self):
        priority = PaymentProviderPriorityFactory(disabled=True)

        assert priority.is_effective is False

    def test_is_not_effective_before_effective_from(self):
        priority = PaymentProviderPriorityFactory(
            effective_from=timezone.now() + timedelta(hours=1)
        )

        assert priority.is_effective is False

    def test_is_not_effective_at_or_after_effective_until(self):
        priority = PaymentProviderPriorityFactory(
            effective_until=timezone.now() - timedelta(seconds=1)
        )

        assert priority.is_effective is False

    def test_is_effective_within_effective_period(self):
        now = timezone.now()
        priority = PaymentProviderPriorityFactory(
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )

        assert priority.is_effective is True

    def test_is_effective_at_exact_start_boundary(self):
        now = timezone.now()
        priority = PaymentProviderPriorityFactory(
            effective_from=now - timedelta(seconds=1),
        )

        assert priority.is_effective is True

    def test_is_not_effective_at_exact_end_boundary(self):
        now = timezone.now()
        priority = PaymentProviderPriorityFactory(
            effective_until=now,
        )

        assert priority.is_effective is False

    def test_updates_fields(self):
        priority = PaymentProviderPriorityFactory()
        priority.priority = 25
        priority.is_enabled = False
        priority.reason = "Updated routing preference"
        priority.metadata = {"updated": True}
        priority.save()

        priority.refresh_from_db()

        assert priority.priority == 25
        assert priority.is_enabled is False
        assert priority.reason == "Updated routing preference"
        assert priority.metadata == {"updated": True}

    def test_unique_configuration_and_rule_constraint(self):
        priority = PaymentProviderPriorityFactory()

        duplicate = PaymentProviderPriority(
            routing_configuration=priority.routing_configuration,
            routing_rule=priority.routing_rule,
            priority=50,
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_different_rules_can_have_priorities_for_same_configuration(self):
        priority = PaymentProviderPriorityFactory()
        another_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=priority.routing_configuration
        )

        another_priority = PaymentProviderPriorityFactory(
            routing_configuration=priority.routing_configuration,
            routing_rule=another_rule,
        )

        assert another_priority.pk is not None
        assert another_priority.routing_configuration_id == (
            priority.routing_configuration_id
        )
        assert another_priority.routing_rule_id != priority.routing_rule_id

    def test_database_unique_constraint(self):
        priority = PaymentProviderPriorityFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPriority.objects.create(
                    routing_configuration=priority.routing_configuration,
                    routing_rule=priority.routing_rule,
                    priority=50,
                )

    def test_database_effective_period_check_constraint(self):
        priority = PaymentProviderPriorityFactory()
        invalid_end = priority.created_at - timedelta(days=1)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPriority.objects.filter(pk=priority.pk).update(
                    effective_from=priority.created_at,
                    effective_until=invalid_end,
                )

    def test_model_ordering(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        lower_priority_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        higher_priority_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )

        lower = PaymentProviderPriorityFactory(
            routing_configuration=configuration,
            routing_rule=lower_priority_rule,
            priority=200,
        )
        higher = PaymentProviderPriorityFactory(
            routing_configuration=configuration,
            routing_rule=higher_priority_rule,
            priority=10,
        )

        results = list(
            PaymentProviderPriority.objects.filter(
                routing_configuration=configuration
            )
        )

        assert results.index(higher) < results.index(lower)

    def test_priority_zero_is_valid(self):
        priority = PaymentProviderPriorityFactory(priority=0)

        assert priority.priority == 0

    def test_effective_start_without_end_is_valid(self):
        priority = PaymentProviderPriorityFactory(
            effective_from=timezone.now() - timedelta(days=1),
        )

        assert priority.pk is not None
        assert priority.is_effective is True

    def test_effective_end_without_start_is_valid(self):
        priority = PaymentProviderPriorityFactory(
            effective_until=timezone.now() + timedelta(days=1),
        )

        assert priority.pk is not None
        assert priority.is_effective is True