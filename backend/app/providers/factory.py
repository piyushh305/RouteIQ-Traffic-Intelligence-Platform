"""Provider factory resolving Live TomTom vs Demo Mode cleanly without silent fallback."""

from app.core.cache import HybridTTLCache
from app.core.config import Settings
from app.providers.base import TrafficProvider
from app.providers.demo import DemoTrafficProvider
from app.providers.tomtom import TomTomProvider


class ProviderRegistry:
    """Holds singleton provider instances for the FastAPI application lifecycle."""

    def __init__(self, settings: Settings, cache: HybridTTLCache) -> None:
        self._settings = settings
        self._demo = DemoTrafficProvider()
        self._tomtom = TomTomProvider(settings, cache) if settings.tomtom_api_key.strip() else None

    def get_provider(self, force_demo: bool = False) -> TrafficProvider:
        if force_demo or self._settings.is_demo_mode or self._tomtom is None:
            return self._demo
        return self._tomtom

    @property
    def demo_provider(self) -> DemoTrafficProvider:
        return self._demo

    async def close(self) -> None:
        if self._tomtom is not None:
            await self._tomtom.close()
        await self._demo.close()
