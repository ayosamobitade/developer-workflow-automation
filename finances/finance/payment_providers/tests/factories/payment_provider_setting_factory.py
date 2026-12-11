import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_configuration.payment_provider_setting import (
    PaymentProviderSetting,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderSettingFactory(DjangoModelFactory):
    """Factory for creating valid payment provider settings."""

    class Meta:
        model = PaymentProviderSetting

    class Params:
        string = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.STRING,
            value=factory.Faker("word"),
        )

        integer = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            value=factory.Sequence(lambda n: n),
        )

        decimal = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.DECIMAL,
            value=factory.Sequence(lambda n: float(n) + 0.5),
        )

        boolean = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
            value=True,
        )

        json = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.JSON,
            value=factory.LazyFunction(
                lambda: {
                    "enabled": True,
                    "mode": "standard",
                    "options": {
                        "retry_attempts": 3,
                    },
                }
            ),
        )

        null = factory.Trait(
            setting_type=PaymentProviderSetting.SettingType.NULL,
            value=None,
        )

        required = factory.Trait(
            is_required=True,
        )

        system = factory.Trait(
            is_system=True,
        )

        inactive = factory.Trait(
            is_active=False,
        )

    provider = factory.SubFactory(PaymentProviderFactory)
    environment = factory.SubFactory(PaymentProviderEnvironmentFactory)

    key = factory.Sequence(lambda n: f"provider.setting.{n}")
    value = factory.LazyFunction(
        lambda: {
            "enabled": True,
            "mode": "standard",
        }
    )
    setting_type = PaymentProviderSetting.SettingType.JSON
    description = factory.Faker("sentence")
    is_active = True
    is_required = False
    is_system = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)