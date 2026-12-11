import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_providers.services.provider_configuration.payment_provider_setting_service import (
    SETTING_MUTABLE_FIELDS,
    activate_payment_provider_setting,
    bulk_update_payment_provider_setting_status,
    clone_payment_provider_setting,
    create_payment_provider_setting,
    deactivate_payment_provider_setting,
    delete_payment_provider_setting,
    filter_payment_provider_settings,
    get_payment_provider_settings_count,
    get_payment_provider_settings_type_counts,
    list_active_payment_provider_settings,
    list_active_payment_provider_settings_by_type,
    list_active_required_payment_provider_settings,
    list_active_system_payment_provider_settings,
    list_inactive_payment_provider_settings,
    list_latest_payment_provider_settings,
    list_payment_provider_settings,
    list_payment_provider_settings_by_display_order,
    list_payment_provider_settings_by_environment,
    list_payment_provider_settings_by_keys,
    list_payment_provider_settings_by_provider,
    list_payment_provider_settings_by_status,
    list_payment_provider_settings_by_type,
    list_payment_provider_settings_ordered,
    list_required_payment_provider_settings,
    list_system_payment_provider_settings,
    mark_payment_provider_setting_optional,
    mark_payment_provider_setting_required,
    payment_provider_setting_key_exists,
    provider_environment_has_setting,
    retrieve_payment_provider_setting,
    retrieve_payment_provider_setting_by_key,
    search_provider_settings,
    update_payment_provider_setting,
    update_payment_provider_setting_display_order,
    update_payment_provider_setting_metadata,
    update_payment_provider_setting_value,
)
from core.finance.payment_providers.tests.factories.payment_provider_setting_factory import (
    PaymentProviderSettingFactory,
)


pytestmark = pytest.mark.django_db


def make_setting(**overrides):
    return PaymentProviderSettingFactory.create(**overrides)


def test_setting_mutable_fields_contains_only_supported_fields():
    assert SETTING_MUTABLE_FIELDS == {
        "key",
        "value",
        "setting_type",
        "description",
        "is_active",
        "is_required",
        "display_order",
        "metadata",
    }


def test_create_payment_provider_setting_creates_valid_setting():
    provider = make_setting().provider
    environment = make_setting(provider=provider).environment

    setting = create_payment_provider_setting(
        provider=provider,
        environment=environment,
        key="  checkout.timeout  ",
        value=30,
        setting_type="INTEGER",
        description="Checkout timeout",
        is_required=True,
        display_order=5,
        metadata={"category": "checkout"},
    )

    assert setting.pk is not None
    assert setting.provider == provider
    assert setting.environment == environment
    assert setting.key == "checkout.timeout"
    assert setting.value == 30
    assert setting.setting_type == "INTEGER"
    assert setting.description == "Checkout timeout"
    assert setting.is_active is True
    assert setting.is_required is True
    assert setting.is_system is False
    assert setting.display_order == 5
    assert setting.metadata == {"category": "checkout"}


def test_create_payment_provider_setting_uses_model_default_value_when_omitted():
    source = make_setting()

    setting = create_payment_provider_setting(
        provider=source.provider,
        environment=source.environment,
        key="new.json.setting",
    )

    assert setting.value == {}
    assert setting.setting_type == "JSON"


def test_create_payment_provider_setting_defaults_metadata_to_empty_dict():
    source = make_setting()

    setting = create_payment_provider_setting(
        provider=source.provider,
        environment=source.environment,
        key="metadata.default",
        metadata=None,
    )

    assert setting.metadata == {}


@pytest.mark.parametrize(
    ("setting_type", "value"),
    [
        ("STRING", "enabled"),
        ("INTEGER", 12),
        ("DECIMAL", 12.5),
        ("BOOLEAN", True),
        ("JSON", {"mode": "automatic"}),
        ("NULL", None),
    ],
)
def test_create_payment_provider_setting_accepts_supported_value_types(
    setting_type,
    value,
):
    source = make_setting()

    setting = create_payment_provider_setting(
        provider=source.provider,
        environment=source.environment,
        key=f"supported.{setting_type.lower()}",
        value=value,
        setting_type=setting_type,
    )

    assert setting.setting_type == setting_type
    assert setting.value == value


@pytest.mark.parametrize(
    ("setting_type", "value"),
    [
        ("STRING", 10),
        ("INTEGER", True),
        ("INTEGER", 1.5),
        ("DECIMAL", True),
        ("DECIMAL", "1.5"),
        ("BOOLEAN", 1),
        ("NULL", "not-null"),
    ],
)
def test_create_payment_provider_setting_rejects_invalid_value_type(
    setting_type,
    value,
):
    source = make_setting()

    with pytest.raises(ValidationError):
        create_payment_provider_setting(
            provider=source.provider,
            environment=source.environment,
            key=f"invalid.{setting_type.lower()}",
            value=value,
            setting_type=setting_type,
        )


@pytest.mark.parametrize(
    "value",
    [
        {"api_key": "secret"},
        {"nested": {"client_secret": "secret"}},
        {"items": [{"password": "secret"}]},
        {"card-number": "4111111111111111"},
    ],
)
def test_create_payment_provider_setting_rejects_sensitive_values(value):
    source = make_setting()

    with pytest.raises(ValidationError):
        create_payment_provider_setting(
            provider=source.provider,
            environment=source.environment,
            key="unsafe.setting",
            value=value,
            setting_type="JSON",
        )


@pytest.mark.parametrize(
    "metadata",
    [
        {"secret": "value"},
        {"nested": {"private_key": "value"}},
        {"items": [{"refresh_token": "value"}]},
    ],
)
def test_create_payment_provider_setting_rejects_sensitive_metadata(metadata):
    source = make_setting()

    with pytest.raises(ValidationError):
        create_payment_provider_setting(
            provider=source.provider,
            environment=source.environment,
            key="unsafe.metadata",
            metadata=metadata,
        )


def test_create_payment_provider_setting_rejects_duplicate_key():
    source = make_setting()

    with pytest.raises(ValidationError):
        create_payment_provider_setting(
            provider=source.provider,
            environment=source.environment,
            key=source.key,
        )


def test_retrieve_payment_provider_setting_returns_existing_setting():
    setting = make_setting()

    result = retrieve_payment_provider_setting(setting.pk)

    assert result.pk == setting.pk


def test_retrieve_payment_provider_setting_raises_for_missing_setting():
    with pytest.raises(ValidationError):
        retrieve_payment_provider_setting("00000000-0000-0000-0000-000000000001")


def test_retrieve_payment_provider_setting_by_key_returns_matching_setting():
    setting = make_setting(key="checkout.timeout")

    result = retrieve_payment_provider_setting_by_key(
        setting.provider_id,
        setting.environment_id,
        " CHECKOUT.TIMEOUT ",
    )

    assert result.pk == setting.pk


def test_retrieve_payment_provider_setting_by_key_raises_when_missing():
    setting = make_setting()

    with pytest.raises(ValidationError):
        retrieve_payment_provider_setting_by_key(
            setting.provider_id,
            setting.environment_id,
            "missing.setting",
        )


def test_update_payment_provider_setting_updates_supported_fields():
    setting = make_setting()

    updated = update_payment_provider_setting(
        setting.pk,
        key="updated.timeout",
        value=45,
        setting_type="INTEGER",
        description="Updated description",
        is_required=True,
        display_order=9,
        metadata={"section": "checkout"},
    )

    setting.refresh_from_db()

    assert updated.pk == setting.pk
    assert setting.key == "updated.timeout"
    assert setting.value == 45
    assert setting.setting_type == "INTEGER"
    assert setting.description == "Updated description"
    assert setting.is_required is True
    assert setting.display_order == 9
    assert setting.metadata == {"section": "checkout"}


@pytest.mark.parametrize(
    "protected_field",
    [
        "provider",
        "provider_id",
        "environment",
        "environment_id",
        "id",
        "pk",
        "created_at",
        "updated_at",
        "is_system",
    ],
)
def test_update_payment_provider_setting_rejects_protected_fields(
    protected_field,
):
    setting = make_setting()

    with pytest.raises(ValidationError):
        update_payment_provider_setting(
            setting.pk,
            **{protected_field: None},
        )


def test_update_payment_provider_setting_rejects_unknown_fields():
    setting = make_setting()

    with pytest.raises(ValidationError):
        update_payment_provider_setting(
            setting.pk,
            unsupported_field="value",
        )


def test_update_payment_provider_setting_raises_for_missing_setting():
    with pytest.raises(ValidationError):
        update_payment_provider_setting(
            "00000000-0000-0000-0000-000000000001",
            description="Updated",
        )


def test_update_payment_provider_setting_rejects_system_setting():
    setting = make_setting(is_system=True)

    with pytest.raises(ValidationError):
        update_payment_provider_setting(
            setting.pk,
            description="Attempted update",
        )


def test_update_payment_provider_setting_value_updates_value_and_type():
    setting = make_setting(
        value={"initial": True},
        setting_type="JSON",
    )

    updated = update_payment_provider_setting_value(
        setting.pk,
        25,
        setting_type="INTEGER",
    )

    assert updated.value == 25
    assert updated.setting_type == "INTEGER"


def test_update_payment_provider_setting_value_preserves_type_when_omitted():
    setting = make_setting(
        value="initial",
        setting_type="STRING",
    )

    updated = update_payment_provider_setting_value(
        setting.pk,
        "updated",
    )

    assert updated.value == "updated"
    assert updated.setting_type == "STRING"


def test_update_payment_provider_setting_value_rejects_type_mismatch():
    setting = make_setting(
        value="initial",
        setting_type="STRING",
    )

    with pytest.raises(ValidationError):
        update_payment_provider_setting_value(
            setting.pk,
            10,
        )


def test_update_payment_provider_setting_metadata_replaces_existing_metadata():
    setting = make_setting(metadata={"old": "value"})

    updated = update_payment_provider_setting_metadata(
        setting.pk,
        {"new": "value"},
    )

    assert updated.metadata == {"new": "value"}


def test_update_payment_provider_setting_metadata_merges_existing_metadata():
    setting = make_setting(
        metadata={
            "existing": "preserved",
            "overwritten": "old",
        },
    )

    updated = update_payment_provider_setting_metadata(
        setting.pk,
        {
            "added": "new",
            "overwritten": "updated",
        },
        merge=True,
    )

    assert updated.metadata == {
        "existing": "preserved",
        "overwritten": "updated",
        "added": "new",
    }


def test_update_payment_provider_setting_metadata_rejects_non_dictionary():
    setting = make_setting()

    with pytest.raises(ValidationError):
        update_payment_provider_setting_metadata(
            setting.pk,
            ["invalid"],
        )


def test_update_payment_provider_setting_metadata_rejects_sensitive_keys():
    setting = make_setting()

    with pytest.raises(ValidationError):
        update_payment_provider_setting_metadata(
            setting.pk,
            {"nested": {"api_key": "secret"}},
            merge=True,
        )


def test_update_payment_provider_setting_metadata_rejects_system_setting():
    setting = make_setting(is_system=True)

    with pytest.raises(ValidationError):
        update_payment_provider_setting_metadata(
            setting.pk,
            {"new": "value"},
        )


def test_update_payment_provider_setting_display_order_updates_order():
    setting = make_setting(display_order=1)

    updated = update_payment_provider_setting_display_order(
        setting.pk,
        20,
    )

    assert updated.display_order == 20


def test_activate_payment_provider_setting_activates_setting():
    setting = make_setting(is_active=False)

    updated = activate_payment_provider_setting(setting.pk)

    assert updated.is_active is True


def test_activate_payment_provider_setting_rejects_system_setting():
    setting = make_setting(is_active=False, is_system=True)

    with pytest.raises(ValidationError):
        activate_payment_provider_setting(setting.pk)


def test_deactivate_payment_provider_setting_deactivates_setting():
    setting = make_setting(is_active=True)

    updated = deactivate_payment_provider_setting(setting.pk)

    assert updated.is_active is False


def test_deactivate_payment_provider_setting_rejects_system_setting():
    setting = make_setting(is_system=True)

    with pytest.raises(ValidationError):
        deactivate_payment_provider_setting(setting.pk)


def test_mark_payment_provider_setting_required_marks_setting_required():
    setting = make_setting(is_required=False)

    updated = mark_payment_provider_setting_required(setting.pk)

    assert updated.is_required is True


def test_mark_payment_provider_setting_optional_marks_setting_optional():
    setting = make_setting(is_required=True)

    updated = mark_payment_provider_setting_optional(setting.pk)

    assert updated.is_required is False


def test_delete_payment_provider_setting_deletes_existing_setting():
    setting = make_setting()
    setting_id = setting.pk

    result = delete_payment_provider_setting(setting_id)

    assert result is True
    assert not type(setting).objects.filter(pk=setting_id).exists()


def test_delete_payment_provider_setting_returns_false_when_missing():
    result = delete_payment_provider_setting(
        "00000000-0000-0000-0000-000000000001",
    )

    assert result is False


def test_delete_payment_provider_setting_rejects_system_setting():
    setting = make_setting(is_system=True)

    with pytest.raises(ValidationError):
        delete_payment_provider_setting(setting.pk)

    assert type(setting).objects.filter(pk=setting.pk).exists()


def test_bulk_update_payment_provider_setting_status_updates_multiple_settings():
    first = make_setting(is_active=True, is_required=False)
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
        is_active=True,
        is_required=False,
    )

    updated = bulk_update_payment_provider_setting_status(
        [first.pk, second.pk],
        is_active=False,
        is_required=True,
    )

    assert {item.pk for item in updated} == {first.pk, second.pk}

    first.refresh_from_db()
    second.refresh_from_db()

    assert first.is_active is False
    assert second.is_active is False
    assert first.is_required is True
    assert second.is_required is True


def test_bulk_update_payment_provider_setting_status_preserves_unspecified_status():
    setting = make_setting(is_active=True, is_required=False)

    updated = bulk_update_payment_provider_setting_status(
        [setting.pk],
        is_required=True,
    )

    setting.refresh_from_db()

    assert len(updated) == 1
    assert setting.is_active is True
    assert setting.is_required is True


def test_bulk_update_payment_provider_setting_status_rejects_no_status_fields():
    setting = make_setting()

    with pytest.raises(ValidationError):
        bulk_update_payment_provider_setting_status([setting.pk])


@pytest.mark.parametrize("setting_ids", ["not-an-id", b"not-an-id"])
def test_bulk_update_payment_provider_setting_status_rejects_string_identifiers(
    setting_ids,
):
    with pytest.raises(ValidationError):
        bulk_update_payment_provider_setting_status(
            setting_ids,
            is_active=False,
        )


def test_bulk_update_payment_provider_setting_status_returns_empty_for_empty_collection():
    assert bulk_update_payment_provider_setting_status(
        [],
        is_active=False,
    ) == []


def test_bulk_update_payment_provider_setting_status_deduplicates_identifiers():
    setting = make_setting()

    updated = bulk_update_payment_provider_setting_status(
        [setting.pk, setting.pk],
        is_required=True,
    )

    assert len(updated) == 1
    assert updated[0].pk == setting.pk


def test_bulk_update_payment_provider_setting_status_rejects_missing_identifiers():
    setting = make_setting()

    with pytest.raises(ValidationError):
        bulk_update_payment_provider_setting_status(
            [setting.pk, "00000000-0000-0000-0000-000000000001"],
            is_active=False,
        )

    setting.refresh_from_db()
    assert setting.is_active is True


def test_bulk_update_payment_provider_setting_status_rejects_system_setting():
    ordinary_setting = make_setting()
    system_setting = make_setting(
        provider=ordinary_setting.provider,
        environment=ordinary_setting.environment,
        is_system=True,
    )

    with pytest.raises(ValidationError):
        bulk_update_payment_provider_setting_status(
            [ordinary_setting.pk, system_setting.pk],
            is_active=False,
        )

    ordinary_setting.refresh_from_db()
    assert ordinary_setting.is_active is True


def test_clone_payment_provider_setting_creates_inactive_non_system_copy():
    source = make_setting(
        key="checkout.timeout",
        value=30,
        setting_type="INTEGER",
        description="Checkout timeout",
        is_active=True,
        is_required=True,
        is_system=False,
        display_order=7,
        metadata={"category": "checkout"},
    )

    cloned = clone_payment_provider_setting(
        source.pk,
        key="checkout.timeout.copy",
    )

    assert cloned.pk != source.pk
    assert cloned.provider_id == source.provider_id
    assert cloned.environment_id == source.environment_id
    assert cloned.key == "checkout.timeout.copy"
    assert cloned.value == source.value
    assert cloned.setting_type == source.setting_type
    assert cloned.description == source.description
    assert cloned.is_active is False
    assert cloned.is_required is True
    assert cloned.is_system is False
    assert cloned.display_order == source.display_order
    assert cloned.metadata == source.metadata


def test_clone_payment_provider_setting_can_be_created_active():
    source = make_setting(key="source.setting")

    cloned = clone_payment_provider_setting(
        source.pk,
        key="active.copy",
        is_active=True,
    )

    assert cloned.is_active is True


def test_clone_payment_provider_setting_uses_source_provider_and_environment_by_default():
    source = make_setting()

    cloned = clone_payment_provider_setting(
        source.pk,
        key="same.environment.copy",
    )

    assert cloned.provider_id == source.provider_id
    assert cloned.environment_id == source.environment_id


def test_clone_payment_provider_setting_rejects_missing_source():
    with pytest.raises(ValidationError):
        clone_payment_provider_setting(
            "00000000-0000-0000-0000-000000000001",
        )


def test_clone_payment_provider_setting_rejects_duplicate_key():
    source = make_setting()

    with pytest.raises(ValidationError):
        clone_payment_provider_setting(source.pk)


def test_clone_payment_provider_setting_does_not_copy_system_protection():
    source = make_setting(is_system=True)

    cloned = clone_payment_provider_setting(
        source.pk,
        key="cloned.system.setting",
    )

    assert cloned.is_system is False


def test_list_payment_provider_settings_returns_all_settings():
    first = make_setting()
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
    )

    results = list(list_payment_provider_settings())

    assert first in results
    assert second in results


def test_list_active_payment_provider_settings_excludes_inactive_settings():
    active = make_setting(is_active=True)
    inactive = make_setting(
        provider=active.provider,
        environment=active.environment,
        is_active=False,
    )

    results = list(list_active_payment_provider_settings())

    assert active in results
    assert inactive not in results


def test_list_inactive_payment_provider_settings_returns_inactive_settings():
    active = make_setting(is_active=True)
    inactive = make_setting(
        provider=active.provider,
        environment=active.environment,
        is_active=False,
    )

    results = list(list_inactive_payment_provider_settings())

    assert inactive in results
    assert active not in results


def test_list_required_payment_provider_settings_returns_required_settings():
    required = make_setting(is_required=True)
    optional = make_setting(
        provider=required.provider,
        environment=required.environment,
        is_required=False,
    )

    results = list(list_required_payment_provider_settings())

    assert required in results
    assert optional not in results


def test_list_system_payment_provider_settings_returns_system_settings():
    system = make_setting(is_system=True)
    ordinary = make_setting(
        provider=system.provider,
        environment=system.environment,
        is_system=False,
    )

    results = list(list_system_payment_provider_settings())

    assert system in results
    assert ordinary not in results


def test_list_active_required_payment_provider_settings_filters_both_statuses():
    active_required = make_setting(is_active=True, is_required=True)
    inactive_required = make_setting(
        provider=active_required.provider,
        environment=active_required.environment,
        is_active=False,
        is_required=True,
    )
    active_optional = make_setting(
        provider=active_required.provider,
        environment=active_required.environment,
        is_active=True,
        is_required=False,
    )

    results = list(list_active_required_payment_provider_settings())

    assert active_required in results
    assert inactive_required not in results
    assert active_optional not in results


def test_list_active_system_payment_provider_settings_filters_both_statuses():
    active_system = make_setting(is_active=True, is_system=True)
    inactive_system = make_setting(
        provider=active_system.provider,
        environment=active_system.environment,
        is_active=False,
        is_system=True,
    )
    active_ordinary = make_setting(
        provider=active_system.provider,
        environment=active_system.environment,
        is_active=True,
        is_system=False,
    )

    results = list(list_active_system_payment_provider_settings())

    assert active_system in results
    assert inactive_system not in results
    assert active_ordinary not in results


def test_list_payment_provider_settings_by_provider_filters_provider():
    first = make_setting()
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
    )
    other = make_setting()

    results = list(list_payment_provider_settings_by_provider(first.provider_id))

    assert first in results
    assert second in results
    assert other not in results


def test_list_payment_provider_settings_by_environment_filters_environment():
    first = make_setting()
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
    )
    other = make_setting()

    results = list(
        list_payment_provider_settings_by_environment(first.environment_id)
    )

    assert first in results
    assert second in results
    assert other not in results


def test_list_payment_provider_settings_by_type_filters_type():
    json_setting = make_setting(setting_type="JSON")
    string_setting = make_setting(
        provider=json_setting.provider,
        environment=json_setting.environment,
        setting_type="STRING",
        value="value",
    )

    results = list(list_payment_provider_settings_by_type("STRING"))

    assert string_setting in results
    assert json_setting not in results


def test_list_payment_provider_settings_by_status_applies_all_supplied_filters():
    matching = make_setting(
        is_active=True,
        is_required=True,
        is_system=False,
    )
    nonmatching = make_setting(
        provider=matching.provider,
        environment=matching.environment,
        is_active=True,
        is_required=False,
        is_system=False,
    )

    results = list(
        list_payment_provider_settings_by_status(
            is_active=True,
            is_required=True,
            is_system=False,
        )
    )

    assert matching in results
    assert nonmatching not in results


def test_filter_payment_provider_settings_applies_optional_filters():
    matching = make_setting(
        key="checkout.timeout",
        value=30,
        setting_type="INTEGER",
        is_active=True,
        is_required=True,
        is_system=False,
    )
    nonmatching = make_setting(
        provider=matching.provider,
        environment=matching.environment,
        key="checkout.enabled",
        value=True,
        setting_type="BOOLEAN",
        is_active=True,
        is_required=False,
        is_system=False,
    )

    results = list(
        filter_payment_provider_settings(
            provider_id=matching.provider_id,
            environment_id=matching.environment_id,
            setting_type="INTEGER",
            key=" CHECKOUT.TIMEOUT ",
            is_active=True,
            is_required=True,
            is_system=False,
        )
    )

    assert results == [matching]
    assert nonmatching not in results


def test_filter_payment_provider_settings_supports_creation_date_filters():
    setting = make_setting()

    results = list(
        filter_payment_provider_settings(
            created_after=setting.created_at,
            created_before=setting.created_at,
        )
    )

    assert setting in results


def test_search_provider_settings_searches_by_key():
    setting = make_setting(key="checkout.timeout")

    results = list(search_provider_settings("timeout"))

    assert setting in results


def test_search_provider_settings_searches_by_description():
    setting = make_setting(description="Controls checkout processing duration")

    results = list(search_provider_settings("processing duration"))

    assert setting in results


def test_search_provider_settings_searches_by_provider_name():
    setting = make_setting()

    results = list(search_provider_settings(setting.provider.name))

    assert setting in results


def test_search_provider_settings_searches_by_environment_name():
    setting = make_setting()

    results = list(search_provider_settings(setting.environment.name))

    assert setting in results


def test_search_provider_settings_can_be_scoped_to_provider():
    setting = make_setting()
    other = make_setting()

    results = list(
        search_provider_settings(
            setting.key,
            provider_id=setting.provider_id,
        )
    )

    assert setting in results
    assert other not in results


def test_search_provider_settings_can_be_scoped_to_environment():
    setting = make_setting()
    other = make_setting()

    results = list(
        search_provider_settings(
            setting.key,
            environment_id=setting.environment_id,
        )
    )

    assert setting in results
    assert other not in results


@pytest.mark.parametrize("search_term", ["", " ", "\t", "\n"])
def test_search_provider_settings_returns_empty_for_blank_search(search_term):
    make_setting()

    assert list(search_provider_settings(search_term)) == []


def test_list_payment_provider_settings_by_keys_normalizes_keys():
    first = make_setting(key="checkout.timeout")
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
        key="checkout.enabled",
        value=True,
        setting_type="BOOLEAN",
    )
    third = make_setting(
        provider=first.provider,
        environment=first.environment,
        key="checkout.region",
    )

    results = list(
        list_payment_provider_settings_by_keys(
            first.provider_id,
            first.environment_id,
            [" CHECKOUT.TIMEOUT ", "checkout.enabled"],
        )
    )

    assert first in results
    assert second in results
    assert third not in results


def test_list_payment_provider_settings_by_keys_returns_empty_for_no_valid_keys():
    setting = make_setting()

    results = list(
        list_payment_provider_settings_by_keys(
            setting.provider_id,
            setting.environment_id,
            [" ", None, 10],
        )
    )

    assert results == []


def test_list_payment_provider_settings_by_keys_can_filter_active_status():
    active = make_setting(is_active=True)
    inactive = make_setting(
        provider=active.provider,
        environment=active.environment,
        key="inactive.setting",
        is_active=False,
    )

    results = list(
        list_payment_provider_settings_by_keys(
            active.provider_id,
            active.environment_id,
            [active.key, inactive.key],
            is_active=True,
        )
    )

    assert active in results
    assert inactive not in results


def test_list_active_payment_provider_settings_by_type_filters_provider_environment_and_type():
    matching = make_setting(
        setting_type="STRING",
        value="enabled",
        is_active=True,
    )
    inactive = make_setting(
        provider=matching.provider,
        environment=matching.environment,
        key="inactive.string",
        setting_type="STRING",
        value="disabled",
        is_active=False,
    )
    other_type = make_setting(
        provider=matching.provider,
        environment=matching.environment,
        key="boolean.setting",
        setting_type="BOOLEAN",
        value=True,
        is_active=True,
    )

    results = list(
        list_active_payment_provider_settings_by_type(
            matching.provider_id,
            matching.environment_id,
            "STRING",
        )
    )

    assert matching in results
    assert inactive not in results
    assert other_type not in results


def test_list_payment_provider_settings_by_display_order_orders_by_priority_then_key():
    first = make_setting(
        key="z.setting",
        display_order=2,
    )
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
        key="b.setting",
        display_order=1,
    )
    third = make_setting(
        provider=first.provider,
        environment=first.environment,
        key="a.setting",
        display_order=1,
    )

    results = list(
        list_payment_provider_settings_by_display_order(
            first.provider_id,
            first.environment_id,
        )
    )

    assert results.index(third) < results.index(second) < results.index(first)


def test_list_payment_provider_settings_by_display_order_can_filter_active_status():
    active = make_setting(is_active=True)
    inactive = make_setting(
        provider=active.provider,
        environment=active.environment,
        is_active=False,
    )

    results = list(
        list_payment_provider_settings_by_display_order(
            active.provider_id,
            active.environment_id,
            is_active=True,
        )
    )

    assert active in results
    assert inactive not in results


def test_list_latest_payment_provider_settings_returns_newest_first():
    first = make_setting()
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
    )

    results = list(list_latest_payment_provider_settings())

    assert results.index(second) < results.index(first)


def test_list_latest_payment_provider_settings_supports_provider_and_environment_filters():
    first = make_setting()
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
    )
    other = make_setting()

    results = list(
        list_latest_payment_provider_settings(
            provider_id=first.provider_id,
            environment_id=first.environment_id,
        )
    )

    assert first in results
    assert second in results
    assert other not in results


@pytest.mark.parametrize("limit", [0, -1])
def test_list_latest_payment_provider_settings_supports_non_positive_limits(limit):
    make_setting()

    results = list(list_latest_payment_provider_settings(limit=limit))

    assert results == []


def test_list_latest_payment_provider_settings_limits_result_count():
    first = make_setting()
    make_setting(
        provider=first.provider,
        environment=first.environment,
    )
    make_setting(
        provider=first.provider,
        environment=first.environment,
    )

    results = list(
        list_latest_payment_provider_settings(
            provider_id=first.provider_id,
            environment_id=first.environment_id,
            limit=2,
        )
    )

    assert len(results) == 2


def test_list_payment_provider_settings_ordered_uses_custom_ordering():
    first = make_setting(display_order=1)
    second = make_setting(
        provider=first.provider,
        environment=first.environment,
        display_order=2,
    )

    results = list(
        list_payment_provider_settings_ordered(
            order_by=("-display_order",)
        )
    )

    assert results.index(second) < results.index(first)


def test_list_payment_provider_settings_ordered_uses_model_default_when_omitted():
    setting = make_setting()

    results = list(list_payment_provider_settings_ordered())

    assert setting in results


def test_payment_provider_setting_key_exists_returns_true_for_existing_key():
    setting = make_setting()

    assert payment_provider_setting_key_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key=setting.key.upper(),
    ) is True


def test_payment_provider_setting_key_exists_returns_false_for_missing_key():
    setting = make_setting()

    assert payment_provider_setting_key_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key="missing.setting",
    ) is False


def test_payment_provider_setting_key_exists_supports_excluding_current_setting():
    setting = make_setting()

    assert payment_provider_setting_key_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key=setting.key,
        exclude_id=setting.pk,
    ) is False


def test_provider_environment_has_setting_returns_true_for_existing_key():
    setting = make_setting()

    assert provider_environment_has_setting(
        setting.provider_id,
        setting.environment_id,
        setting.key,
    ) is True


def test_provider_environment_has_setting_returns_false_for_missing_key():
    setting = make_setting()

    assert provider_environment_has_setting(
        setting.provider_id,
        setting.environment_id,
        "missing.setting",
    ) is False


def test_provider_environment_has_setting_active_only_requires_active_setting():
    active = make_setting(is_active=True)
    inactive = make_setting(
        provider=active.provider,
        environment=active.environment,
        key="inactive.setting",
        is_active=False,
    )

    assert provider_environment_has_setting(
        active.provider_id,
        active.environment_id,
        active.key,
        active_only=True,
    ) is True

    assert provider_environment_has_setting(
        inactive.provider_id,
        inactive.environment_id,
        inactive.key,
        active_only=True,
    ) is False


def test_get_payment_provider_settings_count_applies_all_filters():
    matching = make_setting(
        setting_type="INTEGER",
        value=10,
        is_active=True,
        is_required=True,
        is_system=False,
    )
    make_setting(
        provider=matching.provider,
        environment=matching.environment,
        setting_type="STRING",
        value="value",
        is_active=True,
        is_required=True,
        is_system=False,
    )

    count = get_payment_provider_settings_count(
        provider_id=matching.provider_id,
        environment_id=matching.environment_id,
        setting_type="INTEGER",
        is_active=True,
        is_required=True,
        is_system=False,
    )

    assert count == 1


def test_get_payment_provider_settings_count_returns_zero_when_no_records_match():
    setting = make_setting()

    count = get_payment_provider_settings_count(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key="not-supported",
    ) if False else get_payment_provider_settings_count(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        setting_type="NULL",
    )

    assert count == 0


def test_get_payment_provider_settings_type_counts_returns_grouped_counts():
    first = make_setting(
        setting_type="STRING",
        value="one",
    )
    make_setting(
        provider=first.provider,
        environment=first.environment,
        key="second.string",
        setting_type="STRING",
        value="two",
    )
    make_setting(
        provider=first.provider,
        environment=first.environment,
        key="boolean.setting",
        setting_type="BOOLEAN",
        value=True,
    )

    counts = get_payment_provider_settings_type_counts(
        provider_id=first.provider_id,
        environment_id=first.environment_id,
    )

    assert counts == {
        "STRING": 2,
        "BOOLEAN": 1,
    }


def test_get_payment_provider_settings_type_counts_can_filter_active_status():
    active = make_setting(
        setting_type="STRING",
        value="active",
        is_active=True,
    )
    make_setting(
        provider=active.provider,
        environment=active.environment,
        key="inactive.string",
        setting_type="STRING",
        value="inactive",
        is_active=False,
    )

    counts = get_payment_provider_settings_type_counts(
        provider_id=active.provider_id,
        environment_id=active.environment_id,
        is_active=True,
    )

    assert counts == {"STRING": 1}


def test_retrieved_settings_have_related_provider_and_environment_available():
    setting = make_setting()

    result = retrieve_payment_provider_setting(setting.pk)

    assert result.provider.pk == setting.provider_id
    assert result.environment.pk == setting.environment_id


def test_list_payment_provider_settings_returns_queryset():
    result = list_payment_provider_settings()

    assert hasattr(result, "filter")
    assert hasattr(result, "select_related")