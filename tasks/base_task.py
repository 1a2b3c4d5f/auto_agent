"""
任务基类
所有任务模块继承此类，统一接口
"""

import logging
import time
from abc import ABC, abstractmethod


class BaseTask(ABC):
    """任务基类"""

    name: str = "base"
    description: str = ""

    def __init__(self, adb, vision, config: dict):
        self.adb = adb
        self.vision = vision
        self.config = config
        self.logger = logging.getLogger(f"zmxy_agent.task.{self.name}")
        self.task_config = config.get("tasks", {}).get(self.name, {})
        self.max_retries = self.task_config.get("max_retries", 3)
        self.enabled = self.task_config.get("enabled", True)

    @abstractmethod
    def execute(self) -> bool:
        """
        执行任务
        Returns: True 表示成功完成，False 表示失败
        """
        pass

    def run(self) -> bool:
        """运行任务（带重试）"""
        if not self.enabled:
            self.logger.info(f"任务 {self.name} 已禁用，跳过")
            return True

        self.logger.info(f"▶ 开始任务: {self.name} — {self.description}")

        for attempt in range(1, self.max_retries + 1):
            self.logger.info(f"  尝试 {attempt}/{self.max_retries}")
            try:
                success = self.execute()
                if success:
                    self.logger.info(f"✅ 任务 {self.name} 完成")
                    return True
                else:
                    self.logger.warning(f"  尝试 {attempt} 失败")
            except Exception as e:
                self.logger.error(f"  尝试 {attempt} 异常: {e}", exc_info=True)

            if attempt < self.max_retries:
                self.logger.info(f"  等待 3 秒后重试...")
                time.sleep(3)
                # 尝试恢复到主界面
                self._recover()

        self.logger.error(f"❌ 任务 {self.name} 在 {self.max_retries} 次尝试后失败")
        return False

    def _recover(self):
        """异常恢复：尝试返回主界面"""
        self.logger.info("  尝试恢复到主界面...")
        for _ in range(3):
            self.adb.back()
            time.sleep(1)
        # 截图检查是否回到主界面
        shot = self.adb.screenshot()
        if shot:
            match = self.vision.find_template(shot, "main_ui_home", threshold=0.7)
            if match:
                self.logger.info("  已回到主界面")
                return
        self.logger.warning("  未能确认是否回到主界面")

    def wait_and_tap(
        self,
        template_name: str,
        timeout: int = 30,
        threshold: float = 0.8
    ) -> bool:
        """等待模板出现并点击"""
        match = self.vision.wait_for_template(
            self.adb, template_name, timeout=timeout, threshold=threshold
        )
        if match:
            self.adb.tap(match[0], match[1])
            return True
        self.logger.warning(f"未找到 {template_name}")
        return False

    def tap_if_found(self, template_name: str, threshold: float = 0.8) -> bool:
        """如果模板存在则点击"""
        shot = self.adb.screenshot()
        if not shot:
            return False
        match = self.vision.find_template(shot, template_name, threshold)
        if match:
            self.adb.tap(match[0], match[1])
            return True
        return False
