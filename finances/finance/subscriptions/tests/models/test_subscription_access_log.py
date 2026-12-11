from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.subscriptions.models.analytics_and_audit.subscription_access_log import (
SubscriptionAccessLog,
)
from core.finance.subscriptions.tests.factories.subscription_access_log_factory import (
SubscriptionAccessLogFactory,
)

pytestmark = pytest.mark.django_db

class TestSubscriptionAccessLogFactory:
"""Tests for SubscriptionAccessLogFactory."""

Code
def test_factory_creates_valid_instance(self):
    access_log = SubscriptionAccessLogFactory()

    assert isinstance(access_log, SubscriptionAccessLog)
    assert access_log.pk is not None
    assert isinstance(access_log.pk, uuid.UUID)
    assert access_log.result == SubscriptionAccessLog.AccessResult.GRANTED
    assert access_log.action == SubscriptionAccessLog.AccessAction.ACCESS
    assert access_log.source == SubscriptionAccessLog.AccessSource.WEB

def test_factory_creates_persisted_instance(self):
    access_log = SubscriptionAccessLogFactory()

    assert access_log.pk is not None
    assert SubscriptionAccessLog.objects.filter(pk=access_log.pk).exists()

def test_factory_generates_unique_identifiers(self):
    first = SubscriptionAccessLogFactory()
    second = SubscriptionAccessLogFactory()

    assert first.pk != second.pk
    assert first.request_id != second.request_id
    assert first.correlation_id != second.correlation_id
    assert first.session_identifier != second.session_identifier

def test_factory_supports_granted_access(self):
    access_log = SubscriptionAccessLogFactory(granted=True)

    assert access_log.result == SubscriptionAccessLog.AccessResult.GRANTED
    assert access_log.is_granted is True
    assert access_log.is_denied is False

def test_factory_supports_denied_access(self):
    access_log = SubscriptionAccessLogFactory(denied=True)

    assert access_log.result == SubscriptionAccessLog.AccessResult.DENIED
    assert access_log.is_denied is True
    assert access_log.is_granted is False
    assert access_log.denial_reason

def test_factory_supports_custom_evaluation_details(self):
    details = {
        "subscription_valid": True,
        "entitlement_available": False,
        "failed_check": "entitlement",
    }

    access_log = SubscriptionAccessLogFactory(
        with_evaluation_details=details
    )

    assert access_log.evaluation_details == details

def test_factory_supports_custom_metadata(self):
    metadata = {
        "environment": "production",
        "application": "cbt",
    }

    access_log = SubscriptionAccessLogFactory(
        with_metadata=metadata
    )

    assert access_log.metadata == metadata

def test_factory_supports_custom_action(self):
    access_log = SubscriptionAccessLogFactory(
        action=SubscriptionAccessLog.AccessAction.DOWNLOAD
    )

    assert access_log.action == SubscriptionAccessLog.AccessAction.DOWNLOAD

def test_factory_supports_custom_source(self):
    access_log = SubscriptionAccessLogFactory(
        source=SubscriptionAccessLog.AccessSource.API
    )

    assert access_log.source == SubscriptionAccessLog.AccessSource.API

class TestSubscriptionAccessLogModel:
"""Tests for SubscriptionAccessLog model behavior."""

def test_model_uses_expected_database_table(self):
    assert (
        SubscriptionAccessLog._meta.db_table
        == "finance_subscription_access_logs"
    )

def test_model_uses_expected_app_label(self):
    assert SubscriptionAccessLog._meta.app_label == "subscriptions"

def test_model_has_uuid_primary_key(self):
    access_log = SubscriptionAccessLogFactory()

    assert isinstance(access_log.pk, uuid.UUID)
    assert access_log._meta.pk.name == "id"

def test_model_verbose_names(self):
    assert (
        SubscriptionAccessLog._meta.verbose_name
        == "Subscription Access Log"
    )
    assert (
        SubscriptionAccessLog._meta.verbose_name_plural
        == "Subscription Access Logs"
    )

def test_model_default_ordering(self):
    assert SubscriptionAccessLog._meta.ordering == (
        "-occurred_at",
        "-created_at",
    )

def test_model_default_action(self):
    access_log = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.action == SubscriptionAccessLog.AccessAction.ACCESS

def test_model_default_source(self):
    access_log = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.source == SubscriptionAccessLog.AccessSource.WEB

def test_model_default_evaluation_details(self):
    access_log = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.evaluation_details == {}

def test_model_default_metadata(self):
    access_log = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.metadata == {}

def test_json_field_defaults_are_independent(self):
    first = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )
    second = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    first.metadata["environment"] = "production"

    assert second.metadata == {}

def test_occurred_at_defaults_to_current_time(self):
    before = timezone.now()

    access_log = SubscriptionAccessLog.objects.create(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    after = timezone.now()

    assert before <= access_log.occurred_at <= after

def test_created_at_is_automatically_populated(self):
    access_log = SubscriptionAccessLogFactory()

    assert access_log.created_at is not None

def test_created_at_is_automatically_managed(self):
    access_log = SubscriptionAccessLogFactory()

    assert access_log.created_at is not None

def test_subscription_is_optional(self):
    access_log = SubscriptionAccessLogFactory(subscription=None)

    assert access_log.subscription is None

def test_user_is_optional(self):
    access_log = SubscriptionAccessLogFactory(user=None)

    assert access_log.user is None

def test_optional_fields_accept_blank_values(self):
    access_log = SubscriptionAccessLogFactory(
        resource_type="",
        resource_identifier="",
        feature_code="",
        entitlement_code="",
        access_policy_code="",
        denial_reason="",
        reason="",
        request_id="",
        correlation_id="",
        session_identifier="",
        user_agent="",
        request_method="",
        request_path="",
        domain="",
        context_identifier="",
        organization_identifier="",
        country_code="",
        ip_address=None,
        evaluation_duration_ms=None,
    )

    assert access_log.resource_type == ""
    assert access_log.resource_identifier == ""
    assert access_log.feature_code == ""
    assert access_log.entitlement_code == ""
    assert access_log.access_policy_code == ""
    assert access_log.denial_reason == ""
    assert access_log.reason == ""
    assert access_log.ip_address is None
    assert access_log.evaluation_duration_ms is None

def test_all_access_actions_are_valid_choices(self):
    expected = {
        "ACCESS",
        "VIEW",
        "CREATE",
        "UPDATE",
        "DELETE",
        "DOWNLOAD",
        "UPLOAD",
        "EXECUTE",
        "API_REQUEST",
        "FEATURE_USE",
        "ENTITLEMENT_CHECK",
        "LIMIT_CHECK",
        "OTHER",
    }

    actual = {
        choice
        for choice, _ in SubscriptionAccessLog.AccessAction.choices
    }

    assert actual == expected

def test_all_access_results_are_valid_choices(self):
    expected = {
        "GRANTED",
        "DENIED",
        "RESTRICTED",
        "EXPIRED",
        "REQUIRES_PAYMENT",
        "REQUIRES_UPGRADE",
        "REQUIRES_APPROVAL",
        "LIMIT_EXCEEDED",
        "ERROR",
    }

    actual = {
        choice
        for choice, _ in SubscriptionAccessLog.AccessResult.choices
    }

    assert actual == expected

def test_all_access_sources_are_valid_choices(self):
    expected = {
        "WEB",
        "MOBILE",
        "API",
        "ADMIN",
        "BACKGROUND",
        "SYSTEM",
        "INTEGRATION",
        "OTHER",
    }

    actual = {
        choice
        for choice, _ in SubscriptionAccessLog.AccessSource.choices
    }

    assert actual == expected

@pytest.mark.parametrize(
    "result",
    SubscriptionAccessLog.AccessResult.values,
)
def test_model_accepts_all_access_results(self, result):
    access_log = SubscriptionAccessLogFactory(result=result)

    assert access_log.result == result

@pytest.mark.parametrize(
    "action",
    SubscriptionAccessLog.AccessAction.values,
)
def test_model_accepts_all_access_actions(self, action):
    access_log = SubscriptionAccessLogFactory(action=action)

    assert access_log.action == action

@pytest.mark.parametrize(
    "source",
    SubscriptionAccessLog.AccessSource.values,
)
def test_model_accepts_all_access_sources(self, source):
    access_log = SubscriptionAccessLogFactory(source=source)

    assert access_log.source == source

def test_is_granted_returns_true_for_granted_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.is_granted is True

def test_is_granted_returns_false_for_denied_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.DENIED
    )

    assert access_log.is_granted is False

def test_is_denied_returns_true_for_denied_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.DENIED
    )

    assert access_log.is_denied is True

def test_is_denied_returns_false_for_granted_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert access_log.is_denied is False

def test_str_includes_granted_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.GRANTED,
        action=SubscriptionAccessLog.AccessAction.VIEW,
    )

    assert "Granted access" in str(access_log)
    assert "View" in str(access_log)
    assert "No subscription" in str(access_log)

def test_str_includes_denied_result(self):
    access_log = SubscriptionAccessLogFactory(
        result=SubscriptionAccessLog.AccessResult.DENIED,
        action=SubscriptionAccessLog.AccessAction.DOWNLOAD,
    )

    result = str(access_log)

    assert "Denied access" in result
    assert "Download" in result

def test_str_includes_subscription_identifier_when_available(self):
    access_log = SubscriptionAccessLogFactory()

    expected = str(access_log.subscription_id or "No subscription")

    assert expected in str(access_log)

def test_access_log_is_persisted(self):
    access_log = SubscriptionAccessLogFactory()

    assert SubscriptionAccessLog.objects.filter(
        pk=access_log.pk
    ).exists()

def test_access_log_can_be_retrieved_from_database(self):
    access_log = SubscriptionAccessLogFactory(
        feature_code="exam_management"
    )

    retrieved = SubscriptionAccessLog.objects.get(pk=access_log.pk)

    assert retrieved.feature_code == "exam_management"
    assert retrieved.pk == access_log.pk

def test_access_log_ordering_uses_occurred_at_descending(self):
    now = timezone.now()

    older = SubscriptionAccessLogFactory(
        occurred_at=now - timedelta(hours=2)
    )
    newer = SubscriptionAccessLogFactory(
        occurred_at=now - timedelta(hours=1)
    )

    records = list(SubscriptionAccessLog.objects.all())

    assert records.index(newer) < records.index(older)

def test_access_log_can_store_structured_evaluation_details(self):
    details = {
        "checks": {
            "subscription_active": True,
            "feature_enabled": True,
            "usage_within_limit": True,
        },
        "decision": "GRANTED",
    }

    access_log = SubscriptionAccessLogFactory(
        evaluation_details=details
    )

    access_log.refresh_from_db()

    assert access_log.evaluation_details == details

def test_access_log_can_store_structured_metadata(self):
    metadata = {
        "application_version": "1.0.0",
        "environment": "production",
        "device": {
            "type": "desktop",
            "platform": "linux",
        },
    }

    access_log = SubscriptionAccessLogFactory(metadata=metadata)

    access_log.refresh_from_db()

    assert access_log.metadata == metadata

class TestSubscriptionAccessLogImmutability:
"""Tests for access log immutability."""

def test_existing_record_cannot_be_saved_again(self):
    access_log = SubscriptionAccessLogFactory()

    access_log.reason = "Modified reason"

    with pytest.raises(
        ValueError,
        match="immutable and cannot be updated",
    ):
        access_log.save()

def test_existing_record_cannot_be_saved_with_update_fields(self):
    access_log = SubscriptionAccessLogFactory()

    access_log.reason = "Modified reason"

    with pytest.raises(
        ValueError,
        match="immutable and cannot be updated",
    ):
        access_log.save(update_fields=["reason"])

def test_existing_record_cannot_be_deleted(self):
    access_log = SubscriptionAccessLogFactory()

    with pytest.raises(
        ValueError,
        match="cannot be individually deleted",
    ):
        access_log.delete()

def test_failed_save_does_not_modify_database_record(self):
    access_log = SubscriptionAccessLogFactory(
        reason="Original reason"
    )

    access_log.reason = "Modified reason"

    with pytest.raises(ValueError):
        access_log.save()

    persisted = SubscriptionAccessLog.objects.get(pk=access_log.pk)

    assert persisted.reason == "Original reason"

def test_failed_delete_does_not_remove_database_record(self):
    access_log = SubscriptionAccessLogFactory()

    with pytest.raises(ValueError):
        access_log.delete()

    assert SubscriptionAccessLog.objects.filter(
        pk=access_log.pk
    ).exists()

class TestSubscriptionAccessLogValidation:
"""Tests for model field and database constraint validation."""

def test_negative_evaluation_duration_fails_validation(self):
    access_log = SubscriptionAccessLogFactory.build(
        evaluation_duration_ms=-1
    )

    with pytest.raises(ValidationError):
        access_log.full_clean()

def test_negative_evaluation_duration_violates_database_constraint(self):
    access_log = SubscriptionAccessLogFactory.build(
        evaluation_duration_ms=-1
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            access_log.save(force_insert=True)

def test_zero_evaluation_duration_is_valid(self):
    access_log = SubscriptionAccessLogFactory(
        evaluation_duration_ms=0
    )

    assert access_log.evaluation_duration_ms == 0

def test_positive_evaluation_duration_is_valid(self):
    access_log = SubscriptionAccessLogFactory(
        evaluation_duration_ms=250
    )

    assert access_log.evaluation_duration_ms == 250

def test_null_evaluation_duration_is_valid(self):
    access_log = SubscriptionAccessLogFactory(
        evaluation_duration_ms=None
    )

    assert access_log.evaluation_duration_ms is None

def test_invalid_ip_address_fails_validation(self):
    access_log = SubscriptionAccessLogFactory.build(
        ip_address="999.999.999.999"
    )

    with pytest.raises(ValidationError):
        access_log.full_clean()

def test_country_code_maximum_length_is_two(self):
    field = SubscriptionAccessLog._meta.get_field("country_code")

    assert field.max_length == 2

def test_request_method_maximum_length_is_ten(self):
    field = SubscriptionAccessLog._meta.get_field("request_method")

    assert field.max_length == 10

def test_request_path_maximum_length_is_2048(self):
    field = SubscriptionAccessLog._meta.get_field("request_path")

    assert field.max_length == 2048

def test_request_id_is_indexed(self):
    field = SubscriptionAccessLog._meta.get_field("request_id")

    assert field.db_index is True

def test_occurred_at_is_indexed(self):
    field = SubscriptionAccessLog._meta.get_field("occurred_at")

    assert field.db_index is True

def test_evaluation_duration_constraint_is_registered(self):
    constraint_names = {
        constraint.name
        for constraint in SubscriptionAccessLog._meta.constraints
    }

    assert "sub_access_duration_nonnegative" in constraint_names

class TestSubscriptionAccessLogIndexes:
"""Tests for database indexes."""

def test_expected_indexes_are_registered(self):
    expected_indexes = {
        "sub_access_sub_time_idx",
        "sub_access_user_time_idx",
        "sub_access_result_time_idx",
        "sub_access_action_time_idx",
        "sub_access_feature_time_idx",
        "sub_access_context_time_idx",
        "sub_access_request_idx",
    }

    actual_indexes = {
        index.name
        for index in SubscriptionAccessLog._meta.indexes
    }

    assert expected_indexes.issubset(actual_indexes)

def test_subscription_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_sub_time_idx"
    )

    assert index.fields == ["subscription", "-occurred_at"]

def test_user_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_user_time_idx"
    )

    assert index.fields == ["user", "-occurred_at"]

def test_result_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_result_time_idx"
    )

    assert index.fields == ["result", "-occurred_at"]

def test_action_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_action_time_idx"
    )

    assert index.fields == ["action", "-occurred_at"]

def test_feature_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_feature_time_idx"
    )

    assert index.fields == ["feature_code", "-occurred_at"]

def test_context_occurred_at_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_context_time_idx"
    )

    assert index.fields == ["context_identifier", "-occurred_at"]

def test_request_id_index_fields(self):
    index = next(
        index
        for index in SubscriptionAccessLog._meta.indexes
        if index.name == "sub_access_request_idx"
    )

    assert index.fields == ["request_id"]