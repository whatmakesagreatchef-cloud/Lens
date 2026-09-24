"""AI vision layer.

Each AI service is wrapped in a `VisionProvider`. To add a new one (another
vendor, a local model, ...), write a class implementing `VisionProvider.analyse`
and register it in `factory.py`. Nothing else in the app needs to change.
"""

from chef_vision.vision.base import VisionError, VisionProvider
from chef_vision.vision.factory import available_providers, create_provider

__all__ = ["VisionError", "VisionProvider", "available_providers", "create_provider"]
