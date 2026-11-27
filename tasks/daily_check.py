"""
日常任务检查模块
检查并完成日常击杀任务
"""

import time
import logging

from .base_task import BaseTask


class DailyCheckTask(BaseTask):
    name = "daily_check"
    description = "检查并完成日常击杀任务"

    def execute(self) -> bool:
        """
        日常任务流程：
        1. 从主界面进入日常任务列表
        2. 查看任务要求（击杀目标副本和数量）
        3. 进入对应副本自动刷怪
        4. 完成后返回领取奖励
        """
        self.logger.info("开始日常任务检查...")

        if not self._ensure_main_ui():
            return False

        # 进入日常任务
        if not self.tap_if_found("daily_task_entry"):
            self.logger.warning("未找到日常任务入口")
            return False

        time.sleep(2)

        # 检查日常任务列表
        tasks = self._scan_tasks()
        if not tasks:
            self.logger.info("没有待完成的日常任务")
            self.adb.back()
            return True

        self.logger.info(f"发现 {len(tasks)} 个日常任务")

        # 逐个完成任务
        for task in tasks:
            self.logger.info(f"  处理任务: {task}")
            self._complete_task(task)
            time.sleep(1)

        # 返回主界面
        self.adb.back()
        time.sleep(1)

        return True

    def _scan_tasks(self) -> list:
        """扫描日常任务列表"""
        # 截图并识别任务项
        shot = self.adb.screenshot()
        if not shot:
            return []

        tasks = []
        # 尝试匹配未完成的任务
        # 这里使用模板匹配识别任务条目
        matches = self.vision.find_all(
            self.vision.load_screenshot(shot),
            self.vision.load_template("daily_task_unfinished"),
            threshold=0.75
        ) if self.vision.load_template("daily_task_unfinished") else []

        for x, y, conf in matches:
            tasks.append({"x": x, "y": y, "conf": conf})
            self.logger.info(f"  发现未完成任务: ({x},{y}) conf={conf:.2f}")

        return tasks

    def _complete_task(self, task: dict):
        """完成单个日常任务"""
        # 点击任务进入
        self.adb.tap(task["x"], task["y"])
        time.sleep(2)

        # 点击前往/接受按钮
        self.tap_if_found("daily_task_go")
        time.sleep(2)

        # 等待战斗结束（复用副本战斗逻辑）
        start = time.time()
        timeout = self.config.get("tasks", {}).get("dungeon", {}).get("battle_timeout", 120)
        while time.time() - start < timeout:
            shot = self.adb.screenshot()
            if shot:
                if self.vision.find_template(shot, "dungeon_result_title", threshold=0.7):
                    self.tap_if_found("dungeon_result_confirm")
                    time.sleep(1)
                    break
            time.sleep(3)

        # 返回
        self.adb.back()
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
