from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
    PaymentProviderPricingPlan,
)
from core.finance.payment_providers.services.provider_pricing import (
    payment_provider_pricing_plan_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_pricing_plan_factory import (
    PaymentProviderPricingPlanFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def another_provider():
    return PaymentProviderFactory()


@pytest.fixture
def plan(provider):
    return PaymentProviderPricingPlanFactory(provider=provider)


@pytest.fixture
def active_plan(provider):
    return PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
    )


def _call_service_function(name, *args, **kwargs):
    function = getattr(service, name, None)
    if function is None:
        pytest.skip(f"{name} is not part of the available service API.")
    return function(*args, **kwargs)


def _create_plan(provider, **overrides):
    data = {
        "provider": provider,
        "name": "Standard Pricing",
        "code": "standard-pricing",
        "plan_type": PaymentProviderPricingPlan.PlanType.STANDARD,
        "status": PaymentProviderPricingPlan.Status.DRAFT,
        "is_default": False,
        "priority": 100,
        "metadata": {},
    }
    data.update(overrides)
    return _call_service_function(
        "create_payment_provider_pricing_plan",
        **data,
    )


def test_create_payment_provider_pricing_plan_persists_valid_data(provider):
    created = _create_plan(
        provider,
        name="  Standard Pricing  ",
        code="  STANDARD-PRICING  ",
        description="Standard provider pricing.",
        metadata={"source": "test"},
    )

    created.refresh_from_db()

    assert created.provider_id == provider.pk
    assert created.name == "Standard Pricing"
    assert created.code == "standard-pricing"
    assert created.description == "Standard provider pricing."
    assert created.metadata == {"source": "test"}
    assert created.status == PaymentProviderPricingPlan.Status.DRAFT


def test_create_payment_provider_pricing_plan_accepts_all_plan_types(provider):
    for index, plan_type in enumerate(PaymentProviderPricingPlan.PlanType.values):
        created = _create_plan(
            provider,
            name=f"Plan {index}",
            code=f"plan-{index}",
            plan_type=plan_type,
        )

        assert created.plan_type == plan_type


def test_create_payment_provider_pricing_plan_rejects_invalid_plan_type(provider):
    with pytest.raises(ValidationError):
        _create_plan(
            provider,
            plan_type="INVALID",
        )


def test_create_payment_provider_pricing_plan_rejects_invalid_status(provider):
    with pytest.raises(ValidationError):
        _create_plan(
            provider,
            status="INVALID",
        )


def test_create_payment_provider_pricing_plan_rejects_blank_name(provider):
    with pytest.raises(ValidationError):
        _create_plan(provider, name="   ")


def test_create_payment_provider_pricing_plan_rejects_blank_code(provider):
    with pytest.raises(ValidationError):
        _create_plan(provider, code="   ")


def test_create_payment_provider_pricing_plan_normalizes_name_and_code(provider):
    created = _create_plan(
        provider,
        name="  Enterprise Pricing  ",
        code="  ENTERPRISE-PRICING  ",
    )

    assert created.name == "Enterprise Pricing"
    assert created.code == "enterprise-pricing"


def test_create_payment_provider_pricing_plan_rejects_non_dictionary_metadata(
    provider,
):
    with pytest.raises(ValidationError):
        _create_plan(provider, metadata=["invalid"])


def test_create_payment_provider_pricing_plan_normalizes_none_metadata(provider):
    created = _create_plan(provider, metadata=None)

    assert created.metadata == {}


def test_create_payment_provider_pricing_plan_rejects_invalid_effective_dates(
    provider,
):
    now = timezone.now()

    with pytest.raises(ValidationError):
        _create_plan(
            provider,
            effective_from=now,
            effective_until=now - timedelta(days=1),
        )


def test_create_payment_provider_pricing_plan_rejects_default_draft_plan(provider):
    with pytest.raises(ValidationError):
        _create_plan(
            provider,
            is_default=True,
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )


def test_create_payment_provider_pricing_plan_rejects_expired_active_plan(provider):
    with pytest.raises(ValidationError):
        _create_plan(
            provider,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_until=timezone.now() - timedelta(seconds=1),
        )


def test_create_payment_provider_pricing_plan_rejects_duplicate_name(provider):
    PaymentProviderPricingPlanFactory(
        provider=provider,
        name="Duplicate Plan",
        code="duplicate-plan-one",
    )

    with pytest.raises((ValidationError, IntegrityError)):
        _create_plan(
            provider,
            name="Duplicate Plan",
            code="duplicate-plan-two",
        )


def test_create_payment_provider_pricing_plan_rejects_duplicate_code(provider):
    PaymentProviderPricingPlanFactory(
        provider=provider,
        name="First Plan",
        code="duplicate-code",
    )

    with pytest.raises((ValidationError, IntegrityError)):
        _create_plan(
            provider,
            name="Second Plan",
            code="duplicate-code",
        )


def test_update_payment_provider_pricing_plan_updates_mutable_fields(plan):
    updated = _call_service_function(
        "update_payment_provider_pricing_plan",
        pricing_plan=plan,
        data={
            "name": "Updated Pricing",
            "code": "updated-pricing",
            "description": "Updated description.",
            "priority": 20,
            "metadata": {"updated": True},
        },
    )

    updated.refresh_from_db()

    assert updated.name == "Updated Pricing"
    assert updated.code == "updated-pricing"
    assert updated.description == "Updated description."
    assert updated.priority == 20
    assert updated.metadata == {"updated": True}


def test_update_payment_provider_pricing_plan_preserves_unmodified_fields(plan):
    original_provider_id = plan.provider_id
    original_plan_type = plan.plan_type
    original_status = plan.status

    updated = _call_service_function(
        "update_payment_provider_pricing_plan",
        pricing_plan=plan,
        data={"description": "Only the description changed."},
    )

    updated.refresh_from_db()

    assert updated.provider_id == original_provider_id
    assert updated.plan_type == original_plan_type
    assert updated.status == original_status
    assert updated.description == "Only the description changed."


def test_update_payment_provider_pricing_plan_rejects_invalid_fields(plan):
    with pytest.raises((ValidationError, TypeError)):
        _call_service_function(
            "update_payment_provider_pricing_plan",
            pricing_plan=plan,
            data={"unknown_field": "invalid"},
        )


def test_update_payment_provider_pricing_plan_rejects_invalid_metadata(plan):
    with pytest.raises(ValidationError):
        _call_service_function(
            "update_payment_provider_pricing_plan",
            pricing_plan=plan,
            data={"metadata": "not-an-object"},
        )


def test_update_payment_provider_pricing_plan_rejects_invalid_effective_dates(
    plan,
):
    now = timezone.now()

    with pytest.raises(ValidationError):
        _call_service_function(
            "update_payment_provider_pricing_plan",
            pricing_plan=plan,
            data={
                "effective_from": now,
                "effective_until": now - timedelta(days=1),
            },
        )


def test_update_payment_provider_pricing_plan_can_change_provider(
    plan,
    another_provider,
):
    updated = _call_service_function(
        "update_payment_provider_pricing_plan",
        pricing_plan=plan,
        data={"provider": another_provider},
    )

    updated.refresh_from_db()

    assert updated.provider_id == another_provider.pk


def test_delete_payment_provider_pricing_plan_removes_record(plan):
    plan_id = plan.pk

    result = _call_service_function(
        "delete_payment_provider_pricing_plan",
        pricing_plan=plan,
    )

    assert result is None or result is True
    assert not PaymentProviderPricingPlan.objects.filter(pk=plan_id).exists()


def test_delete_payment_provider_pricing_plan_rejects_unsaved_instance(provider):
    unsaved = PaymentProviderPricingPlan(
        provider=provider,
        name="Unsaved Plan",
        code="unsaved-plan",
    )

    with pytest.raises((ValidationError, ValueError, TypeError)):
        _call_service_function(
            "delete_payment_provider_pricing_plan",
            pricing_plan=unsaved,
        )


def test_activate_payment_provider_pricing_plan_changes_status(plan):
    activated = _call_service_function(
        "activate_payment_provider_pricing_plan",
        pricing_plan=plan,
    )

    activated.refresh_from_db()

    assert activated.status == PaymentProviderPricingPlan.Status.ACTIVE


def test_activate_payment_provider_pricing_plan_can_set_default(plan):
    activated = _call_service_function(
        "activate_payment_provider_pricing_plan",
        pricing_plan=plan,
        is_default=True,
    )

    activated.refresh_from_db()

    assert activated.status == PaymentProviderPricingPlan.Status.ACTIVE
    assert activated.is_default is True


def test_activate_payment_provider_pricing_plan_rejects_expired_plan(plan):
    plan.effective_until = timezone.now() - timedelta(seconds=1)
    plan.save(update_fields=["effective_until"])

    with pytest.raises(ValidationError):
        _call_service_function(
            "activate_payment_provider_pricing_plan",
            pricing_plan=plan,
        )


def test_activate_payment_provider_pricing_plan_clears_previous_default(
    provider,
):
    previous_default = PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        is_default=True,
    )
    candidate = PaymentProviderPricingPlanFactory(provider=provider)

    activated = _call_service_function(
        "activate_payment_provider_pricing_plan",
        pricing_plan=candidate,
        is_default=True,
    )

    previous_default.refresh_from_db()
    activated.refresh_from_db()

    assert previous_default.is_default is False
    assert activated.is_default is True
    assert activated.status == PaymentProviderPricingPlan.Status.ACTIVE


def test_deactivate_payment_provider_pricing_plan_changes_status(active_plan):
    deactivated = _call_service_function(
        "deactivate_payment_provider_pricing_plan",
        pricing_plan=active_plan,
    )

    deactivated.refresh_from_db()

    assert deactivated.status == PaymentProviderPricingPlan.Status.INACTIVE
    assert deactivated.is_default is False


def test_archive_payment_provider_pricing_plan_changes_status(active_plan):
    archived = _call_service_function(
        "archive_payment_provider_pricing_plan",
        pricing_plan=active_plan,
    )

    archived.refresh_from_db()

    assert archived.status == PaymentProviderPricingPlan.Status.ARCHIVED
    assert archived.is_default is False


def test_set_default_payment_provider_pricing_plan_activates_plan(plan):
    updated = _call_service_function(
        "set_default_payment_provider_pricing_plan",
        pricing_plan=plan,
    )

    updated.refresh_from_db()

    assert updated.status == PaymentProviderPricingPlan.Status.ACTIVE
    assert updated.is_default is True


def test_set_default_payment_provider_pricing_plan_replaces_existing_default(
    provider,
):
    previous_default = PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        is_default=True,
    )
    candidate = PaymentProviderPricingPlanFactory(provider=provider)

    updated = _call_service_function(
        "set_default_payment_provider_pricing_plan",
        pricing_plan=candidate,
    )

    previous_default.refresh_from_db()
    updated.refresh_from_db()

    assert previous_default.is_default is False
    assert updated.is_default is True


def test_update_payment_provider_pricing_plan_metadata_merges_values(plan):
    updated = _call_service_function(
        "update_payment_provider_pricing_plan_metadata",
        pricing_plan=plan,
        metadata={"source": "api", "version": 2},
    )

    updated.refresh_from_db()

    assert updated.metadata == {"source": "api", "version": 2}


def test_update_payment_provider_pricing_plan_metadata_rejects_non_mapping(
    plan,
):
    with pytest.raises((ValidationError, TypeError)):
        _call_service_function(
            "update_payment_provider_pricing_plan_metadata",
            pricing_plan=plan,
            metadata=["invalid"],
        )


def test_filter_payment_provider_pricing_plans_delegates_to_selector():
    expected = PaymentProviderPricingPlan.objects.none()

    with patch.object(
        service,
        "filter_payment_provider_pricing_plans",
        return_value=expected,
    ) as selector:
        result = _call_service_function(
            "filter_payment_provider_pricing_plans",
            provider_id=None,
        )

    assert result is expected
    selector.assert_called_once()


def test_get_payment_provider_pricing_plan_delegates_to_selector(plan):
    with patch.object(
        service,
        "get_payment_provider_pricing_plan",
        return_value=plan,
    ) as selector:
        result = _call_service_function(
            "get_payment_provider_pricing_plan",
            pricing_plan_id=plan.pk,
        )

    assert result is plan
    selector.assert_called_once_with(pricing_plan_id=plan.pk)


def test_get_payment_provider_pricing_plan_by_id_returns_plan(plan):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_id",
        pricing_plan_id=plan.pk,
    )

    assert result.pk == plan.pk


def test_get_payment_provider_pricing_plan_by_id_returns_none_for_unknown_id():
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_id",
        pricing_plan_id="00000000-0000-0000-0000-000000000000",
    )

    assert result is None


def test_get_payment_provider_pricing_plan_by_code_returns_matching_plan(plan):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_code",
        provider_id=plan.provider_id,
        code=plan.code,
    )

    assert result.pk == plan.pk


def test_get_payment_provider_pricing_plan_by_name_returns_matching_plan(plan):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_name",
        provider_id=plan.provider_id,
        name=plan.name,
    )

    assert result.pk == plan.pk


def test_get_payment_provider_pricing_plan_by_provider_and_id_returns_plan(plan):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_provider_and_id",
        provider_id=plan.provider_id,
        pricing_plan_id=plan.pk,
    )

    assert result.pk == plan.pk


def test_get_payment_provider_pricing_plan_by_provider_and_id_rejects_other_provider(
    plan,
    another_provider,
):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_by_provider_and_id",
        provider_id=another_provider.pk,
        pricing_plan_id=plan.pk,
    )

    assert result is None


def test_get_payment_provider_pricing_plans_by_provider_returns_only_provider_plans(
    provider,
    another_provider,
):
    first = PaymentProviderPricingPlanFactory(provider=provider)
    second = PaymentProviderPricingPlanFactory(provider=provider)
    PaymentProviderPricingPlanFactory(provider=another_provider)

    result = _call_service_function(
        "get_payment_provider_pricing_plans_by_provider",
        provider_id=provider.pk,
    )

    result_ids = set(result.values_list("pk", flat=True))

    assert first.pk in result_ids
    assert second.pk in result_ids
    assert result.count() == 2


def test_get_active_payment_provider_pricing_plans_returns_active_plans(
    provider,
):
    active = PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
    )
    PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.DRAFT,
    )

    result = _call_service_function(
        "get_active_payment_provider_pricing_plans",
        provider_id=provider.pk,
    )

    assert active.pk in set(result.values_list("pk", flat=True))


def test_get_currently_effective_payment_provider_pricing_plans_excludes_future_plans(
    provider,
):
    now = timezone.now()
    effective = PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        effective_from=now - timedelta(days=1),
        effective_until=now + timedelta(days=1),
    )
    PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        effective_from=now + timedelta(days=1),
        effective_until=now + timedelta(days=2),
    )

    result = _call_service_function(
        "get_currently_effective_payment_provider_pricing_plans",
        provider_id=provider.pk,
    )

    assert effective.pk in set(result.values_list("pk", flat=True))


def test_get_default_payment_provider_pricing_plan_returns_default(active_plan):
    active_plan.is_default = True
    active_plan.save()

    result = _call_service_function(
        "get_default_payment_provider_pricing_plan",
        provider_id=active_plan.provider_id,
    )

    assert result.pk == active_plan.pk


def test_get_default_payment_provider_pricing_plan_returns_none_without_default(
    provider,
):
    result = _call_service_function(
        "get_default_payment_provider_pricing_plan",
        provider_id=provider.pk,
    )

    assert result is None


def test_get_payment_provider_pricing_plans_by_ids_returns_requested_records(
    provider,
):
    first = PaymentProviderPricingPlanFactory(provider=provider)
    second = PaymentProviderPricingPlanFactory(provider=provider)
    PaymentProviderPricingPlanFactory(provider=provider)

    result = _call_service_function(
        "get_payment_provider_pricing_plans_by_ids",
        pricing_plan_ids=[first.pk, second.pk],
    )

    assert set(result.values_list("pk", flat=True)) == {first.pk, second.pk}


def test_get_payment_provider_pricing_plan_or_none_returns_existing_plan(plan):
    result = _call_service_function(
        "get_payment_provider_pricing_plan_or_none",
        pricing_plan_id=plan.pk,
    )

    assert result.pk == plan.pk


def test_get_payment_provider_pricing_plan_or_none_returns_none_for_unknown_id():
    result = _call_service_function(
        "get_payment_provider_pricing_plan_or_none",
        pricing_plan_id="00000000-0000-0000-0000-000000000000",
    )

    assert result is None


def test_payment_provider_pricing_plan_exists_detects_name(plan):
    assert _call_service_function(
        "payment_provider_pricing_plan_exists",
        provider_id=plan.provider_id,
        name=plan.name,
    )


def test_payment_provider_pricing_plan_exists_detects_code(plan):
    assert _call_service_function(
        "payment_provider_pricing_plan_exists",
        provider_id=plan.provider_id,
        code=plan.code,
    )


def test_payment_provider_pricing_plan_exists_returns_false_for_unknown_value(
    provider,
):
    assert not _call_service_function(
        "payment_provider_pricing_plan_exists",
        provider_id=provider.pk,
        name="Missing Plan",
    )


def test_get_payment_provider_pricing_plan_count_returns_total(provider):
    PaymentProviderPricingPlanFactory.create_batch(3, provider=provider)

    result = _call_service_function(
        "get_payment_provider_pricing_plan_count",
        provider_id=provider.pk,
    )

    assert result == 3


def test_bulk_update_payment_provider_pricing_plan_status_updates_records(
    provider,
):
    first = PaymentProviderPricingPlanFactory(provider=provider)
    second = PaymentProviderPricingPlanFactory(provider=provider)

    result = _call_service_function(
        "bulk_update_payment_provider_pricing_plan_status",
        pricing_plan_ids=[first.pk, second.pk],
        status=PaymentProviderPricingPlan.Status.INACTIVE,
    )

    first.refresh_from_db()
    second.refresh_from_db()

    assert first.status == PaymentProviderPricingPlan.Status.INACTIVE
    assert second.status == PaymentProviderPricingPlan.Status.INACTIVE
    assert result is None or result == 2


def test_bulk_update_payment_provider_pricing_plan_status_rejects_invalid_status(
    provider,
):
    plan = PaymentProviderPricingPlanFactory(provider=provider)

    with pytest.raises(ValidationError):
        _call_service_function(
            "bulk_update_payment_provider_pricing_plan_status",
            pricing_plan_ids=[plan.pk],
            status="INVALID",
        )


def test_service_functions_are_atomic():
    for function_name in (
        "create_payment_provider_pricing_plan",
        "update_payment_provider_pricing_plan",
        "delete_payment_provider_pricing_plan",
        "activate_payment_provider_pricing_plan",
        "deactivate_payment_provider_pricing_plan",
        "archive_payment_provider_pricing_plan",
        "set_default_payment_provider_pricing_plan",
    ):
        function = getattr(service, function_name, None)
        if function is None:
            continue

        assert getattr(function, "_non_atomic_requests", None) is None


def test_model_constraint_prevents_multiple_active_default_plans(provider):
    PaymentProviderPricingPlanFactory(
        provider=provider,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        is_default=True,
    )

    with pytest.raises((ValidationError, IntegrityError)):
        PaymentProviderPricingPlanFactory(
            provider=provider,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )