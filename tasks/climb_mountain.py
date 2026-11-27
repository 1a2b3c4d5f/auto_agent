"""
爬山任务模块（含剑阵自动升阶）

造梦西游OL 爬山与剑阵说明：
- 爬山 = 须弥山/不周山副本，是获取仙气和剑阵材料的核心玩法
- 75级解锁地狱区域后可进入须弥山
- 不周山副本掉落诛仙四剑碎片（诛仙剑、戮仙剑、陷仙剑、绝仙剑）
- 40个碎片可激活一把仙剑
- 诛仙剑阵合成：法灵精魄*150 + 诛仙四剑
- 剑阵升级材料：法灵精魄（诛仙台/荣誉商店获取）+ 低阶魂器
- 剑阵满阶需约68万经验
- 仙气可通过爬山获取，是进阶问仙所需

自动化流程：
1. 爬山刷怪
   a. 进入须弥山/不周山
   b. 自动战斗刷怪
   c. 收集仙气和碎片
   d. 循环指定次数

2. 剑阵自动升阶（在爬山间隙执行）
   a. 打开炼丹炉
   b. 选择诛仙剑阵
   c. 检查材料是否足够
   d. 执行升阶（吞噬魂器/消耗法灵精魄）
   e. 循环直到无法继续升阶
"""

import time
import logging
import random

from .base_task import BaseTask


class ClimbMountainTask(BaseTask):
    """爬山 + 剑阵自动升阶"""
    name = "climb_mountain"
    description = "自动爬山刷仙气/碎片 + 剑阵自动升阶"

    def __init__(self, adb, vision, config: dict):
        super().__init__(adb, vision, config)
        mc = self.task_config
        # 爬山配置
        self.mountain = mc.get("mountain", "不周山")  # 须弥山/不周山
        self.climb_count = mc.get("climb_count", 10)   # 爬山次数
        self.battle_timeout = mc.get("battle_timeout", 180)
        self.skill_interval = mc.get("skill_interval", 2.0)
        self.skill_slots = mc.get("skill_slots", [1, 2, 3, 4, 5])

        # 剑阵升阶配置
        self.auto_upgrade_sword = mc.get("auto_upgrade_sword", True)  # 自动升阶剑阵
        self.upgrade_max_attempts = mc.get("upgrade_max_attempts", 5)  # 升阶尝试次数
        # 升阶策略：优先用魂器经验包，其次用法灵精魄
        self.upgrade_strategy = mc.get("upgrade_strategy", "soul_weapon")  # soul_weapon / law_essence

    def set_params(self, mountain: str = None, climb_count: int = None,
                   auto_upgrade: bool = None):
        if mountain:
            self.mountain = mountain
        if climb_count:
            self.climb_count = climb_count
        if auto_upgrade is not None:
            self.auto_upgrade_sword = auto_upgrade

    def execute(self) -> bool:
        """执行爬山 + 剑阵升阶"""
        self.logger.info(f"⛰ 开始爬山任务: {self.mountain} x{self.climb_count}")

        if not self._ensure_main_ui():
            return False

        # Phase 1: 爬山刷怪
        climb_success = self._do_climb()

        # Phase 2: 剑阵自动升阶
        upgrade_success = True
        if self.auto_upgrade_sword:
            self.logger.info("⚔ 开始剑阵自动升阶...")
            if not self._ensure_main_ui():
                return climb_success
            upgrade_success = self._upgrade_sword_array()

        # 汇总结果
        self.logger.info(f"⛰ 爬山任务完成: 爬山={'成功' if climb_success else '失败'}, "
                        f"剑阵升阶={'成功' if upgrade_success else '失败/无材料'}")

        return climb_success or upgrade_success

    # ===================== 爬山部分 =====================

    def _do_climb(self) -> bool:
        """执行爬山刷怪"""
        # 进入副本选择
        if not self._enter_dungeon_select():
            return False

        # 选择山副本
        if not self._select_mountain():
            return False

        # 循环刷怪
        completed = 0
        for i in range(self.climb_count):
            self.logger.info(f"  ⛰ 爬山轮次 {i + 1}/{self.climb_count}")

            if not self._start_battle():
                self.logger.warning("  无法开始战斗")
                self._recover()
                if not self._ensure_main_ui():
                    break
                if not self._enter_dungeon_select():
                    break
                if not self._select_mountain():
                    break
                continue

            result = self._auto_combat()

            if result == "win":
                completed += 1
                self.logger.info(f"  ✅ 爬山完成 {completed} 次")
            elif result == "crash":
                self.logger.error("  检测到游戏异常")
                break

            self._handle_result()
            time.sleep(1)

        self.logger.info(f"  爬山完成 {completed}/{self.climb_count} 次")
        return completed > 0

    def _enter_dungeon_select(self) -> bool:
        """进入副本选择"""
        if self.tap_if_found("dungeon_entry", threshold=0.7):
            time.sleep(2)
            return True

        self.logger.info("  尝试通过菜单进入副本...")
        self.adb.tap(200, 480)
        time.sleep(2)

        shot = self.adb.screenshot()
        if shot and self.vision.find_template(shot, "dungeon_select_title", threshold=0.7):
            return True

        self.logger.error("  无法进入副本选择")
        return False

    def _select_mountain(self) -> bool:
        """选择山副本（须弥山/不周山）"""
        self.logger.info(f"  选择山副本: {self.mountain}")

        # 尝试匹配山副本入口
        mountain_templates = [
            f"stage_{self.mountain}",
            f"mountain_{self.mountain}",
            "mountain_entry",
            "xumi_mountain",      # 须弥山
            "buzhou_mountain",    # 不周山
            "buzhou_entry",
        ]

        # 先直接匹配
        shot = self.adb.screenshot()
        if not shot:
            return False

        for tmpl in mountain_templates:
            match = self.vision.find_template(shot, tmpl, threshold=0.7)
            if match:
                self.adb.tap(match[0], match[1])
                time.sleep(2)
                return True

        # 滑动查找（山副本在地图右侧或需要滚动）
        self.logger.info("  尝试滑动查找山副本...")
        for scroll_count in range(5):
            self.adb.swipe(700, 270, 200, 270, 500)
            time.sleep(1)

            shot = self.adb.screenshot()
            if shot:
                for tmpl in mountain_templates:
                    match = self.vision.find_template(shot, tmpl, threshold=0.65)
                    if match:
                        self.adb.tap(match[0], match[1])
                        time.sleep(2)
                        return True

        self.logger.warning(f"  未找到山副本: {self.mountain}")
        return False

    def _start_battle(self) -> bool:
        """开始战斗"""
        for tmpl in ["dungeon_start_button", "battle_start", "enter_battle"]:
            if self.wait_and_tap(tmpl, timeout=10):
                time.sleep(3)
                return True
        return False

    def _auto_combat(self) -> str:
        """自动战斗"""
        self.logger.info("  ⚔ 爬山战斗中...")
        start = time.time()
        skill_index = 0

        while time.time() - start < self.battle_timeout:
            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            # 检测结算
            for win_tmpl in ["dungeon_result_title", "dungeon_result_win",
                            "dungeon_result_next", "combat_result"]:
                if self.vision.find_template(shot, win_tmpl, threshold=0.7):
                    return "win"

            for fail_tmpl in ["dungeon_result_fail", "battle_defeat"]:
                if self.vision.find_template(shot, fail_tmpl, threshold=0.7):
                    return "fail"

            if self._is_black_screen(shot):
                return "crash"

            # 释放技能
            self._cast_skill(skill_index)
            skill_index = (skill_index + 1) % len(self.skill_slots)
            delay = self.skill_interval + random.uniform(-0.3, 0.5)
            time.sleep(max(0.5, delay))

        return "timeout"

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

    def _handle_result(self):
        """处理结算"""
        time.sleep(1)
        for tmpl in ["dungeon_result_next", "dungeon_result_confirm",
                     "confirm_button", "next_button"]:
            if self.tap_if_found(tmpl, threshold=0.65):
                time.sleep(1)
                return
        self.adb.tap(480, 400)
        time.sleep(1)

    # ===================== 剑阵升阶部分 =====================

    def _upgrade_sword_array(self) -> bool:
        """
        剑阵自动升阶流程：
        1. 打开炼丹炉
        2. 选择诛仙剑阵
        3. 执行升阶操作
        4. 循环直到材料不足或达到最大尝试次数
        """
        upgraded = False

        for attempt in range(self.upgrade_max_attempts):
            self.logger.info(f"  ⚔ 剑阵升阶尝试 {attempt + 1}/{self.upgrade_max_attempts}")

            # 确保在主界面
            if not self._ensure_main_ui():
                return upgraded

            # 打开炼丹炉
            if not self._open_furnace():
                self.logger.warning("  无法打开炼丹炉")
                return upgraded

            time.sleep(2)

            # 选择诛仙剑阵
            if not self._select_sword_array():
                self.logger.warning("  无法选择诛仙剑阵")
                self.adb.back()
                return upgraded

            time.sleep(2)

            # 执行升阶
            result = self._do_upgrade()

            if result == "success":
                upgraded = True
                self.logger.info("  ✅ 剑阵升阶成功")
                time.sleep(2)
            elif result == "no_material":
                self.logger.info("  材料不足，停止升阶")
                self.adb.back()
                time.sleep(1)
                break
            elif result == "max_level":
                self.logger.info("  剑阵已满阶")
                self.adb.back()
                time.sleep(1)
                break
            else:
                self.logger.warning("  升阶失败")
                self.adb.back()
                time.sleep(1)

        return upgraded

    def _open_furnace(self) -> bool:
        """打开炼丹炉"""
        self.logger.info("  打开炼丹炉...")

        for tmpl in ["furnace_entry", "alchemist_furnace", "liandanlu_entry",
                     "refine_entry", "forge_entry"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True

        # 备选：可能在主界面菜单中
        if self.tap_if_found("menu_button", threshold=0.7):
            time.sleep(1)
            for tmpl in ["furnace_entry", "alchemist_furnace"]:
                if self.tap_if_found(tmpl, threshold=0.7):
                    time.sleep(2)
                    return True

        self.logger.warning("  无法打开炼丹炉")
        return False

    def _select_sword_array(self) -> bool:
        """在炼丹炉中选择诛仙剑阵"""
        self.logger.info("  选择诛仙剑阵...")

        for tmpl in ["sword_array_icon", "zhuxian_array", "sword_formation",
                     "zhuxian_jianzhen"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True

        # 可能在法宝分类下
        for tmpl in ["artifact_tab", "treasure_tab", "fabao_tab"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(1)
                break

        for tmpl in ["sword_array_icon", "zhuxian_array"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)
                return True

        self.logger.warning("  无法选择诛仙剑阵")
        return False

    def _do_upgrade(self) -> str:
        """
        执行升阶操作
        Returns: "success" / "no_material" / "max_level" / "fail"
        """
        # 检查是否已满阶
        shot = self.adb.screenshot()
        if shot:
            for max_tmpl in ["max_level_mark", "sword_max_level", "fully_upgraded"]:
                if self.vision.find_template(shot, max_tmpl, threshold=0.7):
                    return "max_level"

        # 根据策略选择升阶方式
        if self.upgrade_strategy == "soul_weapon":
            # 策略1：吞噬魂器升阶
            result = self._upgrade_by_soul_weapon()
        else:
            # 策略2：消耗法灵精魄升阶
            result = self._upgrade_by_law_essence()

        return result

    def _upgrade_by_soul_weapon(self) -> str:
        """
        通过吞噬低阶魂器升阶剑阵
        流程：
        1. 点击"吞噬"按钮
        2. 选择低阶魂器作为材料
        3. 确认升阶
        """
        self.logger.info("  使用魂器升阶...")

        # 点击吞噬/升级按钮
        for tmpl in ["swallow_button", "devour_button", "upgrade_button",
                     "enhance_button", "sword_upgrade"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(1)
                break
        else:
            self.logger.warning("  未找到升阶按钮")
            return "fail"

        # 选择低阶魂器作为材料
        # 低阶魂器通常排在前面
        for tmpl in ["soul_weapon_green", "soul_weapon_white",
                     "low_grade_weapon", "material_select"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(0.5)
                break

        # 确认升阶
        time.sleep(1)
        for tmpl in ["confirm_upgrade", "upgrade_confirm", "confirm_button",
                     "swallow_confirm"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)

                # 检查升阶结果
                shot = self.adb.screenshot()
                if shot:
                    # 检测成功提示
                    for success_tmpl in ["upgrade_success", "level_up_effect",
                                         "enhance_success"]:
                        if self.vision.find_template(shot, success_tmpl, threshold=0.7):
                            return "success"
                    # 检测材料不足
                    for no_mat_tmpl in ["not_enough_material", "insufficient_material",
                                        "material_shortage"]:
                        if self.vision.find_template(shot, no_mat_tmpl, threshold=0.7):
                            return "no_material"
                    # 没有明确匹配，假设成功
                    return "success"

                return "fail"

        # 检查是否有"材料不足"提示
        shot = self.adb.screenshot()
        if shot:
            for no_mat_tmpl in ["not_enough_material", "insufficient_material"]:
                if self.vision.find_template(shot, no_mat_tmpl, threshold=0.7):
                    return "no_material"

        self.logger.warning("  升阶流程异常")
        return "fail"

    def _upgrade_by_law_essence(self) -> str:
        """
        通过消耗法灵精魄升阶剑阵
        流程：
        1. 点击升级按钮
        2. 确认消耗法灵精魄
        3. 确认升阶
        """
        self.logger.info("  使用法灵精魄升阶...")

        # 点击升级按钮
        for tmpl in ["upgrade_button", "enhance_button", "sword_upgrade",
                     "law_essence_upgrade"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(1)
                break
        else:
            return "fail"

        # 确认消耗
        for tmpl in ["confirm_upgrade", "upgrade_confirm", "confirm_button"]:
            if self.tap_if_found(tmpl, threshold=0.7):
                time.sleep(2)

                # 检查结果
                shot = self.adb.screenshot()
                if shot:
                    for success_tmpl in ["upgrade_success", "level_up_effect"]:
                        if self.vision.find_template(shot, success_tmpl, threshold=0.7):
                            return "success"
                    for no_mat_tmpl in ["not_enough_material", "insufficient_material"]:
                        if self.vision.find_template(shot, no_mat_tmpl, threshold=0.7):
                            return "no_material"
                    return "success"
                return "fail"

        return "fail"

    # ===================== 工具方法 =====================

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
