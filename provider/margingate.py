from collections.abc import Mapping

from dify_plugin import ModelProvider


class MarginGateProvider(ModelProvider):
    def validate_provider_credentials(self, credentials: Mapping) -> None:
        # Customizable models only: each model's credentials are checked when it is added.
        pass
