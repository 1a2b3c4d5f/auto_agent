"""
悬赏任务模块
造梦西游OL悬赏系统：日常任务 + 悬赏任务
"""

import time
import logging

from .base_task import BaseTask


class BountyTask(BaseTask):
    name = "bounty"
    description = "完成悬赏榜日常任务和悬赏任务"

    def __init__(self, adb, vision, config: dict):
        super().__init__(adb, vision, config)
        self.max_count = self.task_config.get("max_count", 5)
        self.prefer_high_star = self.task_config.get("prefer_high_star", True)

    def execute(self) -> bool:
        """
        悬赏流程：
        1. 从主界面进入悬赏榜
        2. 循环接取并完成悬赏任务
        3. 领取奖励
        4. 返回主界面
        """
        self.logger.info("开始悬赏任务...")

        if not self._ensure_main_ui():
            return False

        # 进入悬赏榜
        if not self.tap_if_found("bounty_entry"):
            self.logger.warning("未找到悬赏入口")
            return False

        time.sleep(2)

        # 确认进入悬赏榜
        shot = self.adb.screenshot()
        if shot:
            if not self.vision.find_template(shot, "bounty_board_title", threshold=0.7):
                self.logger.warning("未进入悬赏榜")
                self.adb.back()
                return False

        completed = 0
        for i in range(self.max_count):
            self.logger.info(f"  悬赏轮次 {i + 1}/{self.max_count}")

            # 尝试接取悬赏任务
            if not self._accept_bounty():
                self.logger.info("  没有可用悬赏任务")
                break

            time.sleep(2)

            # 进入战斗
            if not self._start_combat():
                self.logger.warning("  无法开始悬赏战斗")
                continue

            # 等待战斗结束
            if not self._wait_combat_end():
                self.logger.warning("  战斗超时")
                self._recover()
                continue

            # 领取奖励
            self._claim_reward()
            completed += 1
            time.sleep(2)

        self.logger.info(f"悬赏任务完成，共完成 {completed} 个")

        # 返回主界面
        self.adb.back()
        time.sleep(1)
        self.adb.back()
        time.sleep(1)

        return True

    def _accept_bounty(self) -> bool:
        """接取悬赏任务"""
        shot = self.adb.screenshot()
        if not shot:
            return False

        # 如果偏好高星级，先尝试匹配高星级
        if self.prefer_high_star:
            for star in ["bounty_star_5", "bounty_star_4", "bounty_star_3"]:
                match = self.vision.find_template(shot, star, threshold=0.75)
                if match:
                    self.adb.tap(match[0], match[1])
                    time.sleep(1)
                    break

        # 点击接受悬赏按钮
        return self.wait_and_tap("bounty_accept", timeout=5)

    def _start_combat(self) -> bool:
        """开始悬赏战斗"""
        return self.wait_and_tap("bounty_combat_start", timeout=10)

    def _wait_combat_end(self) -> bool:
        """等待战斗结束"""
        self.logger.info("  等待战斗结束...")
        timeout = self.config.get("tasks", {}).get("dungeon", {}).get("battle_timeout", 120)
        start = time.time()

        while time.time() - start < timeout:
            shot = self.adb.screenshot()
            if shot:
                # 检查是否出现结算界面
                if self.vision.find_template(shot, "combat_result", threshold=0.7):
                    self.logger.info("  战斗结束")
                    return True
                # 检查是否还在战斗中
                in_combat = self.vision.find_template(shot, "bounty_combat_ui", threshold=0.6)
                if not in_combat:
                    # 可能已经结束
                    if self.vision.find_template(shot, "bounty_board_title", threshold=0.7):
                        self.logger.info("  已返回悬赏榜")
                        return True
            time.sleep(3)

        return False

    def _claim_reward(self):
        """领取奖励"""
        self.tap_if_found("reward_confirm")
        time.sleep(1)
        self.tap_if_found("close_button")
        time.sleep(1)

    def _ensure_main_ui(self) -> bool:
        """确保在主界面"""
        shot = self.adb.screenshot()
        if not shot:
            return False
        if self.vision.find_template(shot, "main_ui_home", threshold=0.7):
            return True
        for _ in range(3):
            self.adb.back()
            time.sleep(1)
            shot = self.adb.screenshot()
            if shot and self.vision.find_template(shot, "main_ui_home", threshold=0.7):
                return True
        self.logger.error("无法回到主界面")
        return False
