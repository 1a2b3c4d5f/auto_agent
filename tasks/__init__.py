"""tasks package"""
from .base_task import BaseTask
from .sign_in import SignInTask
from .bounty import BountyTask
from .dungeon import DungeonTask
from .daily_check import DailyCheckTask
from .dragon_palace import DragonPalaceTask
from .reincarnation import ReincarnationTask
from .climb_mountain import ClimbMountainTask

__all__ = [
    "BaseTask",
    "SignInTask",
    "BountyTask",
    "DungeonTask",
    "DailyCheckTask",
    "DragonPalaceTask",
    "ReincarnationTask",
    "ClimbMountainTask",
]
