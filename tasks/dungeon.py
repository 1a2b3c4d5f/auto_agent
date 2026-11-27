"""
副本刷怪任务
自动进入指定副本，战斗，结算，循环
"""

import time
import logging

from .base_task import BaseTask


class DungeonTask(BaseTask):
    name = "dungeon"
    description = "自动刷副本，获取经验和材料"

    def __init__(self, adb, vision, config: dict):
        super().__init__(adb, vision, config)
        self.default_stage = self.task_config.get("default_stage", "天庭")
        self.default_count = self.task_config.get("default_count", 10)
        self.battle_timeout = self.task_config.get("battle_timeout", 120)
        # 可通过运行时参数覆盖
        self.stage = self.default_stage
        self.count = self.default_count

    def set_params(self, stage: str = None, count: int = None):
        """设置副本参数"""
        if stage:
            self.stage = stage
        if count:
            self.count = count

    def execute(self) -> bool:
        """
        副本流程：
        1. 从主界面进入副本选择
        2. 选择目标副本
        3. 进入战斗
        4. 自动战斗（检测结算）
        5. 结算后继续下一轮
        """
        self.logger.info(f"开始副本任务: {self.stage} x{self.count}")

        if not self._ensure_main_ui():
            return False

        # 进入副本选择
        if not self.tap_if_found("dungeon_entry"):
            self.logger.warning("未找到副本入口")
            return False

        time.sleep(2)

        # 选择副本关卡
        if not self._select_stage():
            self.logger.warning(f"无法选择副本: {self.stage}")
            return False

        time.sleep(1)

        # 循环刷副本
        completed = 0
        for i in range(self.count):
            self.logger.info(f"  副本轮次 {i + 1}/{self.count}")

            # 进入战斗
            if not self.wait_and_tap("dungeon_start_button", timeout=10):
                self.logger.warning("  无法开始副本战斗")
                break

            # 等待战斗结束
            if not self._wait_battle_end():
                self.logger.warning("  战斗超时")
                self._recover()
                # 重新进入副本选择
                if not self._ensure_main_ui():
                    break
                if not self.tap_if_found("dungeon_entry"):
                    break
                time.sleep(2)
                self._select_stage()
                continue

            completed += 1
            self.logger.info(f"  副本完成 {completed} 次")

            # 结算后自动进入下一轮或返回选择
            self.tap_if_found("dungeon_result_next")
            time.sleep(1)

            # 如果结算后回到选择界面，重新选择
            shot = self.adb.screenshot()
            if shot:
                if self.vision.find_template(shot, "dungeon_select_title", threshold=0.7):
                    self._select_stage()
                    time.sleep(1)

        self.logger.info(f"副本任务完成，共刷 {completed} 次")

        # 返回主界面
        self.adb.back()
        time.sleep(1)
        self.adb.back()
        time.sleep(1)

        return completed > 0

    def _select_stage(self) -> bool:
        """选择副本关卡"""
        # 根据副本名称选择对应的模板
        stage_template = f"stage_{self.stage}"
        shot = self.adb.screenshot()
        if not shot:
            return False

        match = self.vision.find_template(shot, stage_template, threshold=0.7)
        if match:
            self.adb.tap(match[0], match[1])
            time.sleep(1)
            return True

        # 备选：尝试滑动查找
        self.logger.info(f"  尝试滑动查找副本: {self.stage}")
        for _ in range(3):
            self.adb.swipe(480, 400, 480, 100, 500)
            time.sleep(1)
            shot = self.adb.screenshot()
            if shot:
                match = self.vision.find_template(shot, stage_template, threshold=0.7)
                if match:
                    self.adb.tap(match[0], match[1])
                    time.sleep(1)
                    return True

        self.logger.warning(f"  未找到副本: {self.stage}")
        return False

    def _wait_battle_end(self) -> bool:
        """等待战斗结束"""
        self.logger.info("  等待战斗结束...")
        start = time.time()

        while time.time() - start < self.battle_timeout:
            shot = self.adb.screenshot()
            if shot:
                # 检查结算界面
                if self.vision.find_template(shot, "dungeon_result_title", threshold=0.7):
                    return True
                # 检查战斗失败
                if self.vision.find_template(shot, "dungeon_result_fail", threshold=0.7):
                    self.logger.info("  战斗失败")
                    self.tap_if_found("dungeon_result_confirm")
                    return True
            time.sleep(3)

        return False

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
