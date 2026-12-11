from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_health_incident_selector import (
    PaymentProviderHealthIncidentSelector,
)
from core.finance.payment_providers.tests.factories.payment_provider_health_incident_factory import (
    PaymentProviderHealthIncidentFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderHealthIncidentSelector:
    def test_get_queryset_returns_all_incidents(self):
        first = PaymentProviderHealthIncidentFactory()
        second = PaymentProviderHealthIncidentFactory()
        third = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_queryset()

        assert queryset.count() == 3
        assert set(queryset.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
            third.pk,
        }

    def test_get_queryset_returns_empty_queryset_when_no_incidents_exist(self):
        queryset = PaymentProviderHealthIncidentSelector.get_queryset()

        assert queryset.exists() is False
        assert queryset.count() == 0

    def test_get_queryset_preserves_model_default_ordering(self):
        now = timezone.now()
        oldest = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=3)
        )
        middle = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=2)
        )
        newest = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=1)
        )

        incidents = list(PaymentProviderHealthIncidentSelector.get_queryset())

        assert [incident.pk for incident in incidents] == [
            newest.pk,
            middle.pk,
            oldest.pk,
        ]

    def test_get_queryset_selects_provider_relationship_by_default(
        self,
        django_assert_num_queries,
    ):
        incident = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_queryset()

        with django_assert_num_queries(1):
            retrieved = queryset.get(pk=incident.pk)
            assert retrieved.provider.pk == incident.provider_id

    def test_get_queryset_can_disable_provider_relationship_loading(
        self,
        django_assert_num_queries,
    ):
        incident = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_queryset(
            include_provider=False
        )

        with django_assert_num_queries(2):
            retrieved = queryset.get(pk=incident.pk)
            assert retrieved.provider.pk == incident.provider_id

    def test_get_queryset_is_lazy(self):
        first = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_queryset()

        second = PaymentProviderHealthIncidentFactory()

        assert set(queryset.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_get_queryset_does_not_modify_incidents(self):
        incident = PaymentProviderHealthIncidentFactory(
            title="Original incident title",
            occurrence_count=3,
        )

        queryset = PaymentProviderHealthIncidentSelector.get_queryset()
        list(queryset)

        incident.refresh_from_db()

        assert incident.title == "Original incident title"
        assert incident.occurrence_count == 3

    def test_get_all_returns_all_incidents(self):
        first = PaymentProviderHealthIncidentFactory()
        second = PaymentProviderHealthIncidentFactory()
        third = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_all()

        assert queryset.count() == 3
        assert set(queryset.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
            third.pk,
        }

    def test_get_all_returns_empty_queryset_when_no_incidents_exist(self):
        queryset = PaymentProviderHealthIncidentSelector.get_all()

        assert queryset.exists() is False
        assert queryset.count() == 0

    def test_get_all_uses_model_default_ordering(self):
        now = timezone.now()
        oldest = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=3)
        )
        middle = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=2)
        )
        newest = PaymentProviderHealthIncidentFactory(
            started_at=now - timedelta(days=1)
        )

        incidents = list(PaymentProviderHealthIncidentSelector.get_all())

        assert [incident.pk for incident in incidents] == [
            newest.pk,
            middle.pk,
            oldest.pk,
        ]

    def test_get_all_selects_provider_relationship(
        self,
        django_assert_num_queries,
    ):
        incident = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_all()

        with django_assert_num_queries(1):
            retrieved = queryset.get(pk=incident.pk)
            assert retrieved.provider.pk == incident.provider_id

    def test_get_all_returns_a_queryset(self):
        queryset = PaymentProviderHealthIncidentSelector.get_all()

        assert hasattr(queryset, "filter")
        assert hasattr(queryset, "select_related")
        assert hasattr(queryset, "order_by")

    def test_get_all_is_lazy(self):
        first = PaymentProviderHealthIncidentFactory()

        queryset = PaymentProviderHealthIncidentSelector.get_all()

        second = PaymentProviderHealthIncidentFactory()

        assert set(queryset.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_get_all_does_not_modify_incidents(self):
        incident = PaymentProviderHealthIncidentFactory(
            title="Incident remains unchanged",
            occurrence_count=2,
        )

        list(PaymentProviderHealthIncidentSelector.get_all())

        incident.refresh_from_db()

        assert incident.title == "Incident remains unchanged"
        assert incident.occurrence_count == 2