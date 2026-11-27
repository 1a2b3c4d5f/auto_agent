"""
八道轮回任务模块

造梦西游OL 八道轮回说明：
- 八道轮回是业力系统核心玩法，角色35级解锁
- 位于炼狱地图中的八道轮回山关卡
- 流程：前往炼狱地图 → 挑战八道轮回山 → 挑战神道 → 击败BOSS五官王
- 击败BOSS可获得八道轮回石和业力
- 八道轮回分为多个道：人道、魔道、兽道等，每道对应一个挑战
- 每天有挑战次数限制

自动化流程：
1. 从主界面进入炼狱地图
2. 选择八道轮回山
3. 进入神道挑战
4. 自动战斗击败五官王
5. 领取轮回石和业力奖励
6. 循环挑战下一个道
"""

import time
import logging
import random

from .base_task import BaseTask


class ReincarnationTask(BaseTask):
    """八道轮回自动挑战"""
    name = "reincarnation"
    description = "自动挑战八道轮回，获取轮回石和业力"

    def __init__(self, adb, vision, config: dict):
        super().__init__(adb, vision, config)
        rc = self.task_config
        self.max_rounds = rc.get("max_rounds", 8)       # 最多挑战轮数
        self.battle_timeout = rc.get("battle_timeout", 180)
        self.auto_revive = rc.get("auto_revive", False)   # 死亡后是否自动复活
        self.revive_max = rc.get("revive_max", 3)         # 最多复活次数
        self.skill_interval = rc.get("skill_interval", 2.0)
        self.skill_slots = rc.get("skill_slots", [1, 2, 3, 4, 5])

    def set_params(self, max_rounds: int = None, auto_revive: bool = None):
        if max_rounds:
            self.max_rounds = max_rounds
        if auto_revive is not None:
            self.auto_revive = auto_revive

    def execute(self) -> bool:
        """执行八道轮回挑战"""
        self.logger.info(f"♾ 开始八道轮回挑战 (最多 {self.max_rounds} 轮)")

        if not self._ensure_main_ui():
            return False

        # 进入炼狱地图
        if not self._enter_purgatory():
            return False

        time.sleep(2)

        # 选择八道轮回山
        if not self._select_reincarnation_mountain():
            return False

        time.sleep(2)

        # 循环挑战
        completed = 0
        for i in range(self.max_rounds):
            self.logger.info(f"  ♾ 八道轮回轮次 {i + 1}/{self.max_rounds}")

            # 选择神道
            if not self._select_path():
                self.logger.info("  没有可挑战的道了")
                break

            # 进入战斗
            if not self._start_battle():
                self.logger.warning("  无法开始战斗")
                self._recover()
                continue

            # 自动战斗
            result = self._auto_combat()

            if result == "win":
                completed += 1
                self.logger.info(f"  ✅ 八道轮回完成 {completed} 次")
                self._claim_reward()
            elif result == "fail":
                self.logger.warning("  战斗失败")
                if self.auto_revive:
                    if not self._revive_and_continue():
                        self.logger.warning("  复活失败，跳过本轮")
                        continue
                else:
                    self.logger.info("  跳过本轮（未开启自动复活）")
                    continue
            elif result == "crash":
                self.logger.error("  检测到游戏异常")
                break

            time.sleep(2)

        self.logger.info(f"♾ 八道轮回完成，共挑战 {completed} 次")

        # 返回主界面
        self._back_to_main_ui()

        return completed > 0

    def _enter_purgatory(self) -> bool:
        """进入炼狱地图"""
        self.logger.info("  进入炼狱地图...")

        # 尝试匹配炼狱入口
        for tmpl in ["purgatory_entry", "hell_entry", "lianyu_entry"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True

        # 备选：通过地图选择进入
        if self.tap_if_found("map_entry", threshold=0.7):
            time.sleep(2)
            if self.tap_if_found("purgatory_map", threshold=0.7):
                time.sleep(2)
                return True

        self.logger.warning("  无法进入炼狱地图")
        return False

    def _select_reincarnation_mountain(self) -> bool:
        """选择八道轮回山关卡"""
        self.logger.info("  选择八道轮回山...")

        for tmpl in ["reincarnation_mountain", "badao_entry", "reincarnation_entry"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True

        # 尝试滑动查找
        for _ in range(3):
            self.adb.swipe(700, 270, 200, 270, 500)
            time.sleep(1)
            for tmpl in ["reincarnation_mountain", "badao_entry"]:
                if self.tap_if_found(tmpl, threshold=0.65):
                    time.sleep(2)
                    return True

        self.logger.warning("  未找到八道轮回山")
        return False

    def _select_path(self) -> bool:
        """选择神道（人道/魔道/兽道等）"""
        self.logger.info("  选择挑战的神道...")

        # 优先选择未完成的道
        for path_tmpl in ["path_human", "path_demon", "path_beast",
                         "path_hungry_ghost", "path_hell", "path_asura",
                         "path_devata", "path_brahma"]:
            shot = self.adb.screenshot()
            if not shot:
                continue
            # 检查是否可挑战（未完成）
            match = self.vision.find_template(shot, path_tmpl, threshold=0.7)
            if match:
                self.adb.tap(match[0], match[1])
                time.sleep(1)
                self.logger.info(f"  已选择神道: {path_tmpl}")
                return True

        # 备选：直接点击屏幕上可挑战的道
        # 八道轮回通常有多个道可选，从左到右排列
        for x_offset in [200, 350, 500, 650, 800]:
            shot = self.adb.screenshot()
            if shot:
                # 检查该位置是否有可挑战标记
                # 简化：直接尝试点击
                pass

        self.logger.info("  没有可挑战的道")
        return False

    def _start_battle(self) -> bool:
        """开始战斗"""
        for tmpl in ["reincarnation_battle_start", "dungeon_start_button",
                     "battle_start", "challenge_start"]:
            if self.wait_and_tap(tmpl, timeout=10):
                time.sleep(3)
                return True
        return False

    def _auto_combat(self) -> str:
        """自动战斗"""
        self.logger.info("  ⚔ 八道轮回战斗中...")
        start = time.time()
        skill_index = 0
        revive_count = 0

        while time.time() - start < self.battle_timeout:
            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            # 检测胜利
            for win_tmpl in ["dungeon_result_title", "dungeon_result_win",
                            "reincarnation_result", "victory_icon"]:
                if self.vision.find_template(shot, win_tmpl, threshold=0.7):
                    return "win"

            # 检测失败/死亡
            for fail_tmpl in ["dungeon_result_fail", "battle_defeat", "revive_button"]:
                if self.vision.find_template(shot, fail_tmpl, threshold=0.7):
                    if self.auto_revive and revive_count < self.revive_max:
                        if self._do_revive():
                            revive_count += 1
                            self.logger.info(f"  已复活 ({revive_count}/{self.revive_max})")
                            continue
                    return "fail"

            # 检测黑屏
            if self._is_black_screen(shot):
                return "crash"

            # 释放技能
            self._cast_skill(skill_index)
            skill_index = (skill_index + 1) % len(self.skill_slots)
            delay = self.skill_interval + random.uniform(-0.3, 0.5)
            time.sleep(max(0.5, delay))

        return "timeout"

    def _do_revive(self) -> bool:
        """执行复活"""
        self.logger.info("  尝试复活...")
        for tmpl in ["revive_confirm", "revive_button", "revive_free"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True
        return False

    def _cast_skill(self, skill_index: int):
        """释放技能"""
        skill_positions = {
            1: (780, 450),
            2: (830, 450),
            3: (880, 450),
            4: (780, 500),
            5: (830, 500),
        }
        slot = self.skill_slots[skill_index]
        pos = skill_positions.get(slot)
        if pos:
            self.adb.tap(pos[0], pos[1])

    def _claim_reward(self):
        """领取轮回石和业力奖励"""
        self.logger.info("  领取奖励...")
        time.sleep(1)
        for tmpl in ["reward_confirm", "confirm_button", "close_button",
                     "dungeon_result_next", "continue_button"]:
            if self.tap_if_found(tmpl, threshold=0.65):
                time.sleep(1)
                return
        self.adb.tap(480, 400)
        time.sleep(1)

    def _is_black_screen(self, screenshot_path: str) -> bool:
        """检测黑屏"""
        try:
            import cv2
            import numpy as np
            img = cv2.imread(screenshot_path)
            if img is None:
                return True
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            return np.mean(gray) < 10
        except Exception:
            return False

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
