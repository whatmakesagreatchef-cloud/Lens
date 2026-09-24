"""Chef-specific behaviour: prompts, quick actions and the ask loop.

Future modes (student training, HACCP checks, technique assessment, Kitchen
Memory, recipes and prep lists) belong here, layered on top of the vision
provider rather than inside it.
"""

from chef_vision.assistant.chef_assistant import ChefAnswer, ChefAssistant
from chef_vision.assistant.prompts import QUICK_ACTIONS, SYSTEM_PROMPT, QuickAction

__all__ = ["ChefAnswer", "ChefAssistant", "QUICK_ACTIONS", "SYSTEM_PROMPT", "QuickAction"]
