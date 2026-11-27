"""
每日签到任务
"""

import time
import logging

from .base_task import BaseTask


class SignInTask(BaseTask):
    name = "sign_in"
    description = "每日签到领取奖励"

    def execute(self) -> bool:
        """
        签到流程：
        1. 在主界面找到签到入口并点击
        2. 在签到页面点击签到按钮
        3. 确认领取奖励
        4. 关闭签到页面
        """
        self.logger.info("开始每日签到...")

        # Step 1: 确认在主界面
        if not self._ensure_main_ui():
            return False

        # Step 2: 点击签到入口
        # 签到入口通常在主界面显眼位置，可能是签到图标或活动图标
        if not self.tap_if_found("sign_in_entry"):
            # 备选：尝试点击活动/福利入口
            if not self.tap_if_found("welfare_entry"):
                self.logger.warning("未找到签到入口，可能已完成签到")
                return True  # 可能已经签过了

        time.sleep(2)

        # Step 3: 在签到页面点击签到按钮
        if not self.wait_and_tap("sign_in_button", timeout=10):
            self.logger.warning("未找到签到按钮")
            # 尝试关闭弹窗
            self.adb.back()
            return False

        time.sleep(2)

        # Step 4: 确认领取奖励（可能有确认弹窗）
        self.tap_if_found("confirm_button")
        time.sleep(1)

        # Step 5: 关闭签到页面
        self.tap_if_found("close_button")
        self.adb.back()
        time.sleep(1)

        self.logger.info("签到完成")
        return True

    def _ensure_main_ui(self) -> bool:
        """确保当前在主界面"""
        shot = self.adb.screenshot()
        if not shot:
            return False

        match = self.vision.find_template(shot, "main_ui_home", threshold=0.7)
        if match:
            return True

        # 不在主界面，尝试返回
        self.logger.info("不在主界面，尝试返回...")
        for _ in range(3):
            self.adb.back()
            time.sleep(1)
            shot = self.adb.screenshot()
            if shot:
                match = self.vision.find_template(shot, "main_ui_home", threshold=0.7)
                if match:
                    return True

        self.logger.error("无法回到主界面")
        return False
