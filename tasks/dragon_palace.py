"""
自动刷龙宫任务模块

造梦西游OL 龙宫副本说明：
- 龙宫是前期核心升级副本，推荐用八戒/紫霞角色
- 龙宫分为龙宫一、龙宫二等多个关卡
- 击杀龙宫BOSS有概率掉落八道轮回石（每天最多10个传送石）
- 龙宫1是最常用的挂机刷经验点（配合三倍经验药）

自动化流程：
1. 从主界面进入副本选择
2. 选择龙宫关卡
3. 进入战斗
4. 自动释放技能（普攻+技能循环）
5. 检测战斗结束（结算界面/自动进入下一轮）
6. 循环刷指定次数
7. 自动拾取掉落物品
"""

import time
import logging
import random

from .base_task import BaseTask


class DragonPalaceTask(BaseTask):
    """自动刷龙宫副本"""
    name = "dragon_palace"
    description = "自动刷龙宫副本，获取经验和八道轮回石"

    def __init__(self, adb, vision, config: dict):
        super().__init__(adb, vision, config)
        dc = self.task_config
        self.stage = dc.get("stage", "龙宫1")  # 默认刷龙宫1
        self.count = dc.get("count", 20)       # 默认刷20次
        self.battle_timeout = dc.get("battle_timeout", 180)
        self.use_exp_potion = dc.get("use_exp_potion", False)  # 是否使用三倍经验药
        self.auto_pickup = dc.get("auto_pickup", True)  # 自动拾取
        # 技能释放间隔（秒）
        self.skill_interval = dc.get("skill_interval", 2.0)
        # 技能序列：普攻、技能1、技能2、技能3、大招
        self.skill_slots = dc.get("skill_slots", [1, 2, 3, 4, 5])

    def set_params(self, stage: str = None, count: int = None, use_exp_potion: bool = None):
        """运行时参数设置"""
        if stage:
            self.stage = stage
        if count:
            self.count = count
        if use_exp_potion is not None:
            self.use_exp_potion = use_exp_potion

    def execute(self) -> bool:
        """执行刷龙宫"""
        self.logger.info(f"🐉 开始刷龙宫: {self.stage} x{self.count}")

        if not self._ensure_main_ui():
            return False

        # 可选：使用三倍经验药
        if self.use_exp_potion:
            self._use_exp_potion()

        # 进入副本选择界面
        if not self._enter_dungeon_select():
            return False

        # 选择龙宫关卡
        if not self._select_dragon_palace():
            return False

        # 循环刷副本
        completed = 0
        for i in range(self.count):
            self.logger.info(f"  🐉 龙宫轮次 {i + 1}/{self.count}")

            # 进入战斗
            if not self._start_battle():
                self.logger.warning("  无法开始战斗，尝试恢复...")
                self._recover()
                if not self._ensure_main_ui():
                    break
                if not self._enter_dungeon_select():
                    break
                if not self._select_dragon_palace():
                    break
                continue

            # 自动战斗
            battle_result = self._auto_combat()

            if battle_result == "win":
                completed += 1
                self.logger.info(f"  ✅ 龙宫完成 {completed} 次")
            elif battle_result == "fail":
                self.logger.warning("  战斗失败，继续下一轮")
                completed += 1
            elif battle_result == "crash":
                self.logger.error("  检测到游戏异常")
                break

            # 结算处理
            self._handle_result()

            # 拾取掉落
            if self.auto_pickup:
                self._auto_pickup()

            time.sleep(1)

        self.logger.info(f"🐉 龙宫任务完成，共刷 {completed} 次")

        # 返回主界面
        self._back_to_main_ui()

        return completed > 0

    def _use_exp_potion(self):
        """使用三倍经验药"""
        self.logger.info("  尝试使用三倍经验药...")
        # 打开背包
        if self.tap_if_found("inventory_button", threshold=0.7):
            time.sleep(1)
            # 查找经验药
            if self.tap_if_found("exp_potion_icon", threshold=0.7):
                time.sleep(0.5)
                self.tap_if_found("use_button", threshold=0.7)
                time.sleep(1)
                self.logger.info("  三倍经验药已使用")
            self.adb.back()
            time.sleep(1)

    def _enter_dungeon_select(self) -> bool:
        """进入副本选择界面"""
        # 点击副本入口
        if self.tap_if_found("dungeon_entry", threshold=0.7):
            time.sleep(2)
            return True

        # 备选：尝试点击主界面的副本图标区域
        # 造梦西游OL副入口通常在主界面下方
        self.logger.info("  尝试通过菜单进入副本...")
        self.adb.tap(200, 480)  # 大致位置，需校准
        time.sleep(2)

        shot = self.adb.screenshot()
        if shot and self.vision.find_template(shot, "dungeon_select_title", threshold=0.7):
            return True

        self.logger.error("  无法进入副本选择")
        return False

    def _select_dragon_palace(self) -> bool:
        """选择龙宫关卡"""
        self.logger.info(f"  选择关卡: {self.stage}")

        # 龙宫可能在地图的特定位置，需要滑动到对应区域
        # 先尝试直接匹配
        stage_template = f"stage_{self.stage}"
        shot = self.adb.screenshot()
        if not shot:
            return False

        match = self.vision.find_template(shot, stage_template, threshold=0.7)
        if match:
            self.adb.tap(match[0], match[1])
            time.sleep(1)
            return True

        # 尝试滑动查找龙宫区域
        self.logger.info("  尝试滑动查找龙宫...")
        for scroll_count in range(5):
            # 向左/右滑动切换地图区域
            self.adb.swipe(700, 270, 200, 270, 500)
            time.sleep(1)

            shot = self.adb.screenshot()
            if shot:
                match = self.vision.find_template(shot, stage_template, threshold=0.7)
                if match:
                    self.adb.tap(match[0], match[1])
                    time.sleep(1)
                    return True

        # 备选：尝试通用的龙宫入口模板
        for tmpl in ["dragon_palace_entry", "stage_龙宫", "stage_龙宫1"]:
            shot = self.adb.screenshot()
            if shot:
                match = self.vision.find_template(shot, tmpl, threshold=0.65)
                if match:
                    self.adb.tap(match[0], match[1])
                    time.sleep(1)
                    return True

        self.logger.warning(f"  未找到龙宫关卡: {self.stage}")
        return False

    def _start_battle(self) -> bool:
        """开始战斗"""
        # 点击开始/进入战斗按钮
        if self.wait_and_tap("dungeon_start_button", timeout=10):
            time.sleep(3)  # 等待加载
            return True

        # 备选：尝试点击战斗开始的其他位置
        shot = self.adb.screenshot()
        if shot:
            for tmpl in ["battle_start", "combat_start", "enter_battle"]:
                match = self.vision.find_template(shot, tmpl, threshold=0.65)
                if match:
                    self.adb.tap(match[0], match[1])
                    time.sleep(3)
                    return True

        return False

    def _auto_combat(self) -> str:
        """
        自动战斗逻辑
        造梦西游OL是横版动作游戏，需要主动释放技能
        Returns: "win" / "fail" / "crash" / "timeout"
        """
        self.logger.info("  ⚔ 自动战斗中...")
        start = time.time()
        skill_index = 0

        while time.time() - start < self.battle_timeout:
            # 检测战斗是否结束
            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            # 优先检测结算界面
            for result_tmpl in ["dungeon_result_title", "dungeon_result_win",
                                "dungeon_result_next", "combat_result"]:
                if self.vision.find_template(shot, result_tmpl, threshold=0.7):
                    self.logger.info("  战斗胜利")
                    return "win"

            # 检测失败
            for fail_tmpl in ["dungeon_result_fail", "battle_defeat", "revive_button"]:
                if self.vision.find_template(shot, fail_tmpl, threshold=0.7):
                    self.logger.info("  战斗失败")
                    return "fail"

            # 检测游戏是否闪退（黑屏或桌面）
            if self._is_black_screen(shot):
                self.logger.warning("  检测到黑屏，可能闪退")
                return "crash"

            # 释放技能
            self._cast_skill(skill_index)
            skill_index = (skill_index + 1) % len(self.skill_slots)

            # 随机延迟，模拟人类操作
            delay = self.skill_interval + random.uniform(-0.3, 0.5)
            time.sleep(max(0.5, delay))

        self.logger.warning("  战斗超时")
        return "timeout"

    def _cast_skill(self, skill_index: int):
        """
        释放技能
        造梦西游OL技能按钮通常在右下角
        技能槽位1-5对应不同技能
        """
        # 技能按钮的大致位置（960x540分辨率下）
        # 需根据实际模拟器分辨率校准
        skill_positions = {
            1: (780, 450),  # 普攻
            2: (830, 450),  # 技能1
            3: (880, 450),  # 技能2
            4: (780, 500),  # 技能3
            5: (830, 500),  # 大招
        }

        slot = self.skill_slots[skill_index]
        pos = skill_positions.get(slot)
        if pos:
            self.adb.tap(pos[0], pos[1])
            # 不等待 action_delay，战斗中需要快速操作

    def _is_black_screen(self, screenshot_path: str) -> bool:
        """检测是否黑屏（可能闪退）"""
        try:
            import cv2
            import numpy as np
            img = cv2.imread(screenshot_path)
            if img is None:
                return True
            # 计算平均亮度
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            mean_brightness = np.mean(gray)
            return mean_brightness < 10  # 极暗 = 黑屏
        except Exception:
            return False

    def _handle_result(self):
        """处理结算界面"""
        time.sleep(1)
        # 点击确认/继续
        for tmpl in ["dungeon_result_next", "dungeon_result_confirm",
                     "confirm_button", "next_button", "continue_button"]:
            if self.tap_if_found(tmpl, threshold=0.65):
                time.sleep(1)
                return
        # 如果模板都没匹配，尝试点击屏幕中下部分
        self.adb.tap(480, 400)
        time.sleep(1)

    def _auto_pickup(self):
        """自动拾取掉落物品"""
        # 造梦西游OL通常自动拾取，但有些需要手动点
        for tmpl in ["pickup_button", "auto_pickup", "collect_all"]:
            if self.tap_if_found(tmpl, threshold=0.65):
                time.sleep(0.5)
                return

    def _back_to_main_ui(self):
        """返回主界面"""
        for _ in range(5):
            self.adb.back()
            time.sleep(1)
            shot = self.adb.screenshot()
            if shot and self.vision.find_template(shot, "main_ui_home", threshold=0.7):
                self.logger.info("  已返回主界面")
                return
        self.logger.warning("  未能确认返回主界面")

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
