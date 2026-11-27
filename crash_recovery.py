"""
游戏闪退检测、自动重登 与 登录验证失效重新登录模块

负责：
1. 检测游戏是否闪退/掉线，自动重新启动游戏并登录
2. 检测游戏内登录验证是否失效（token过期/被踢下线/网络断开），
   自动执行重新登录流程

造梦西游OL 包名: com.zmxyol.union (4399官方渠道)
其他渠道包名可能不同，请在 config.yaml 中配置

登录验证失效的常见表现：
- 弹出"登录已失效" / "请重新登录" / "token过期" 提示框
- 弹出"网络已断开" / "与服务器断开连接" 提示
- 被踢下线："该账号在其他设备登录"
- 微信登录7天自动失效
- 服务器繁忙导致掉线
"""

import subprocess
import time
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class CrashRecovery:
    """游戏闪退检测、自动重登 与 登录验证失效重新登录"""

    # 造梦西游OL 常见渠道包名
    KNOWN_PACKAGES = {
        "4399": "com.zmxyol.union",
        "4399_alt": "com.zmxyol.uni",
        "tap": "com.zmxyol.union",
        "huawei": "com.zmxyol.union.huawei",
        "xiaomi": "com.zmxyol.union.xiaomi",
        "oppo": "com.zmxyol.union.oppo",
        "vivo": "com.zmxyol.union.vivo",
    }

    # ── 登录验证失效相关的界面文字关键词 ──
    # 造梦西游OL 登录失效时会在屏幕上弹出提示框
    # 通过模板匹配检测这些提示框
    LOGIN_EXPIRED_TEMPLATES = [
        "login_expired_dialog",       # "登录已失效"弹窗
        "relogin_prompt",              # "请重新登录"提示
        "token_expired",               # "token过期"提示
        "network_disconnected",        # "网络已断开"提示
        "server_disconnected",         # "与服务器断开连接"
        "kicked_offline",              # "该账号在其他设备登录"
        "session_timeout",             # "会话超时"
        "login_failed_retry",          # "登录失败，请重试"
        "server_busy_retry",           # "服务器繁忙，请重试"
    ]

    # ── 重新登录流程中需要匹配的模板 ──
    RELOGIN_TEMPLATES = {
        "confirm_relogin": "confirm_relogin",        # "确认重新登录"按钮
        "relogin_button": "relogin_button",           # "重新登录"按钮
        "ok_button": "ok_button",                     # "确定"按钮
        "retry_button": "retry_button",               # "重试"按钮
        "login_page": "login_page",                   # 登录页面
        "login_button": "login_button",               # 登录按钮
        "start_game_button": "start_game_button",     # 开始游戏按钮
        "server_select": "server_select",             # 选服界面
        "enter_game": "enter_game",                   # 进入游戏按钮
        "account_login": "account_login",             # 账号登录入口
        "wechat_login": "wechat_login",               # 微信登录入口
        "guest_login": "guest_login",                 # 游客登录入口
    }

    def __init__(self, adb, config: dict):
        self.adb = adb
        self.config = config
        crash_config = config.get("crash_recovery", {})
        self.package = crash_config.get("package", "com.zmxyol.union")
        self.activity = crash_config.get("activity", "com.zmxyol.union.UnityPlayerActivity")
        self.max_restart_retries = crash_config.get("max_restart_retries", 5)
        self.restart_cooldown = crash_config.get("restart_cooldown", 30)
        self.health_check_interval = crash_config.get("health_check_interval", 10)
        self.login_timeout = crash_config.get("login_timeout", 120)
        self.last_restart_time = 0
        self.restart_count = 0
        self._consecutive_crashes = 0
        self._max_consecutive = crash_config.get("max_consecutive_crashes", 10)

        # 登录验证失效配置
        relogin_config = config.get("relogin", {})
        self.relogin_enabled = relogin_config.get("enabled", True)
        self.relogin_check_interval = relogin_config.get("check_interval", 15)
        self.relogin_max_retries = relogin_config.get("max_retries", 3)
        self.relogin_timeout = relogin_config.get("timeout", 180)
        self.relogin_cooldown = relogin_config.get("cooldown", 60)
        self.last_relogin_time = 0
        self.relogin_count = 0
        self._consecutive_relogin_failures = 0
        self._max_relogin_failures = relogin_config.get("max_consecutive_failures", 5)

        # 视觉引擎引用（由 agent 注入，用于模板匹配）
        self.vision = None

    def set_vision(self, vision):
        """注入视觉引擎，用于模板匹配"""
        self.vision = vision

    # ================================================================
    #  闪退检测（原有功能）
    # ================================================================

    def is_game_alive(self) -> bool:
        """检测游戏进程是否存活"""
        output = self.adb._run(["shell", "pidof", self.package])
        if not output:
            logger.warning(f"游戏进程不存在 (包名: {self.package})")
            return False

        output = self.adb._run(["shell", "dumpsys", "activity", "activities"])
        if output:
            if self.package in output and ("mResumedActivity" in output or "mFocusedApp" in output):
                return True
            if "mResumedActivity" in output and self.package not in output:
                logger.warning("游戏进程在但不在前台，可能已闪退或被切到后台")
                if "launcher" in output.lower() or "home" in output.lower():
                    logger.warning("当前在桌面，游戏可能已闪退")
                    return False
                return False
        return True

    def is_game_crashed(self) -> bool:
        """综合判断游戏是否闪退"""
        if not self.is_game_alive():
            return True

        output = self.adb._run(["shell", "dumpsys", "window", "windows"])
        if output:
            crash_keywords = ["Application Error", "ANR", "isn't responding",
                           "has stopped", "crashed", "Unfortunately"]
            for kw in crash_keywords:
                if kw.lower() in output.lower():
                    logger.warning(f"检测到崩溃对话框: {kw}")
                    return True

        return False

    def check_and_recover(self) -> bool:
        """检测并恢复游戏（闪退 + 登录失效综合检查）"""
        # 先检查闪退
        if self.is_game_crashed():
            logger.error("🔴 检测到游戏闪退！开始自动恢复...")
            if self._consecutive_crashes >= self._max_consecutive:
                logger.error(f"连续闪退 {self._consecutive_crashes} 次，超过上限 {self._max_consecutive}，停止恢复")
                return False
            if not self.restart_game():
                self._consecutive_crashes += 1
                logger.error(f"重启失败，连续闪退计数: {self._consecutive_crashes}/{self._max_consecutive}")
                return False
            self._consecutive_crashes = 0
            return True

        # 再检查登录验证失效
        if self.relogin_enabled and self.is_login_expired():
            logger.warning("🟡 检测到登录验证失效！开始重新登录...")
            if self._consecutive_relogin_failures >= self._max_relogin_failures:
                logger.error(f"连续重新登录失败 {_consecutive_relogin_failures} 次，"
                           f"超过上限 {self._max_relogin_failures}，尝试完整重启")
                return self.restart_game()
            if not self.relogin():
                self._consecutive_relogin_failures += 1
                logger.error(f"重新登录失败，连续失败计数: "
                           f"{self._consecutive_relogin_failures}/{self._max_relogin_failures}")
                # 重新登录失败，尝试完整重启作为兜底
                logger.info("尝试完整重启游戏作为兜底...")
                return self.restart_game()
            self._consecutive_relogin_failures = 0
            return True

        return True

    def force_stop_game(self):
        """强制停止游戏"""
        logger.info("强制停止游戏...")
        self.adb._run(["shell", "am", "force-stop", self.package])
        time.sleep(3)

        output = self.adb._run(["shell", "pidof", self.package])
        if output:
            logger.warning("进程仍然存在，尝试 kill -9")
            self.adb._run(["shell", "kill", "-9", output.strip()])
            time.sleep(2)

    def start_game(self) -> bool:
        """启动游戏"""
        logger.info(f"启动游戏: {self.package}")
        self.adb._run([
            "shell", "monkey", "-p", self.package,
            "-c", "android.intent.category.LAUNCHER", "1"
        ])
        time.sleep(5)

        output = self.adb._run(["shell", "pidof", self.package])
        if not output:
            logger.error("游戏启动失败，进程不存在")
            return False

        logger.info("游戏进程已启动")
        return True

    def restart_game(self) -> bool:
        """完整重启游戏流程"""
        now = time.time()
        if now - self.last_restart_time < self.restart_cooldown:
            wait = self.restart_cooldown - (now - self.last_restart_time)
            logger.info(f"重启冷却中，等待 {wait:.0f} 秒...")
            time.sleep(wait)

        self.last_restart_time = time.time()
        self.restart_count += 1
        logger.info(f"🔄 第 {self.restart_count} 次重启游戏")

        if self.restart_count > self.max_restart_retries:
            logger.error(f"重启次数超过上限 {self.max_restart_retries}")
            return False

        self.force_stop_game()
        self._dismiss_dialogs()

        if not self.start_game():
            return False

        logger.info("等待游戏加载...")
        if not self._wait_for_game_load():
            logger.error("游戏加载超时")
            return False

        logger.info("等待自动登录...")
        if not self._wait_for_login():
            logger.error("自动登录超时")
            return False

        logger.info("✅ 游戏重启并登录成功")
        return True

    def _dismiss_dialogs(self):
        """清理可能的系统弹窗"""
        for _ in range(3):
            self.adb.tap(480, 350)
            time.sleep(0.5)
            self.adb.back()
            time.sleep(0.5)

    def _wait_for_game_load(self, timeout: int = 60) -> bool:
        """等待游戏加载完成"""
        start = time.time()
        while time.time() - start < timeout:
            output = self.adb._run(["shell", "pidof", self.package])
            if not output:
                logger.warning("游戏进程在加载中消失")
                return False
            time.sleep(self.health_check_interval)

        output = self.adb._run(["shell", "pidof", self.package])
        return bool(output)

    def _wait_for_login(self, timeout: int = None) -> bool:
        """等待自动登录完成"""
        if timeout is None:
            timeout = self.login_timeout

        start = time.time()
        logger.info(f"等待自动登录 (超时 {timeout}s)...")

        while time.time() - start < timeout:
            output = self.adb._run(["shell", "dumpsys", "activity", "activities"])
            if output and self.package in output and "mResumedActivity" in output:
                shot = self.adb.screenshot()
                if shot:
                    time.sleep(5)
                    logger.info("游戏已在前台运行")
                    return True
            time.sleep(3)

        logger.warning("自动登录超时，但游戏可能已运行")
        return True

    # ================================================================
    #  登录验证失效检测与重新登录（新增功能）
    # ================================================================

    def is_login_expired(self) -> bool:
        """
        检测游戏内登录验证是否失效

        造梦西游OL 登录失效的几种表现：
        1. 弹出"登录已失效"/"请重新登录" 提示框
        2. 弹出"网络已断开"/"与服务器断开连接" 提示
        3. 被踢下线："该账号在其他设备登录"
        4. token过期、会话超时等
        5. 微信登录7天自动失效

        检测方式：
        - 视觉模板匹配（检测弹窗中的文字/按钮）
        - 进程存活但长时间停留在非游戏界面（可能停在登录页）
        """
        # 如果游戏进程都不在了，那不是登录失效，是闪退
        if not self.is_game_alive():
            return False

        # 视觉检测：截图并匹配登录失效相关的模板
        shot = self.adb.screenshot()
        if not shot:
            logger.warning("无法截图，跳过登录失效检测")
            return False

        # 如果有视觉引擎，使用模板匹配
        if self.vision:
            for tmpl in self.LOGIN_EXPIRED_TEMPLATES:
                match = self.vision.find_template(shot, tmpl, threshold=0.75)
                if match:
                    logger.warning(f"检测到登录失效提示: {tmpl} (位置={match[0]},{match[1]})")
                    return True

        # 补充检测：通过 dumpsys 检查是否弹出了系统级网络异常对话框
        output = self.adb._run(["shell", "dumpsys", "window", "windows"])
        if output:
            expired_keywords = [
                "登录已失效", "请重新登录", "token", "session",
                "网络异常", "断开连接", "重新连接", "offline",
                "kick", "其他设备", "超时",
            ]
            for kw in expired_keywords:
                if kw.lower() in output.lower():
                    logger.warning(f"检测到登录失效关键词: {kw}")
                    return True

        return False

    def relogin(self) -> bool:
        """
        执行游戏内重新登录流程

        造梦西游OL 重新登录流程：
        1. 检测到登录失效弹窗
        2. 点击"确定"/"重新登录"按钮关闭弹窗
        3. 等待跳转到登录页面
        4. 自动选择登录方式（账号/微信/游客）
        5. 点击登录
        6. 等待选服界面
        7. 选择服务器
        8. 点击进入游戏
        9. 等待加载完成回到主界面

        Returns: True 表示重新登录成功
        """
        # 冷却检查
        now = time.time()
        if now - self.last_relogin_time < self.relogin_cooldown:
            wait = self.relogin_cooldown - (now - self.last_relogin_time)
            logger.info(f"重新登录冷却中，等待 {wait:.0f} 秒...")
            time.sleep(wait)

        self.last_relogin_time = time.time()
        self.relogin_count += 1
        logger.info(f"🔑 第 {self.relogin_count} 次执行重新登录")

        if self.relogin_count > self.relogin_max_retries * 3:
            logger.error("重新登录次数过多，可能存在严重问题")
            return False

        # Step 1: 关闭登录失效弹窗
        if not self._dismiss_login_expired_dialog():
            logger.warning("未能关闭登录失效弹窗，尝试完整重启")
            return self.restart_game()

        time.sleep(2)

        # Step 2: 等待并处理登录页面
        if not self._handle_login_page():
            logger.error("登录页面处理失败")
            return False

        # Step 3: 等待进入游戏主界面
        if not self._wait_for_main_ui():
            logger.error("重新登录后未能进入主界面")
            return False

        logger.info("✅ 重新登录成功，已回到游戏主界面")
        return True

    def _dismiss_login_expired_dialog(self) -> bool:
        """
        关闭登录失效弹窗
        点击弹窗上的"确定"/"重新登录"按钮
        """
        logger.info("  关闭登录失效弹窗...")

        if not self.vision:
            # 没有视觉引擎，尝试盲点
            self._blind_tap_dialog()
            return True

        # 尝试匹配并点击各种确认/重新登录按钮
        confirm_templates = [
            "confirm_relogin",    # "确认重新登录"
            "relogin_button",     # "重新登录"
            "ok_button",          # "确定"
            "retry_button",       # "重试"
            "confirm_button",      # 通用确认
            "close_button",        # 关闭
        ]

        shot = self.adb.screenshot()
        if not shot:
            return False

        for tmpl in confirm_templates:
            match = self.vision.find_template(shot, tmpl, threshold=0.7)
            if match:
                logger.info(f"  点击 {tmpl} ({match[0]},{match[1]})")
                self.adb.tap(match[0], match[1])
                time.sleep(2)
                return True

        # 模板没匹配到，尝试盲点弹窗常见按钮位置
        # 造梦西游OL弹窗按钮通常在屏幕中下方
        logger.info("  模板未匹配，尝试盲点弹窗按钮...")
        self._blind_tap_dialog()
        return True

    def _blind_tap_dialog(self):
        """盲点弹窗常见按钮位置"""
        # 弹窗"确定"按钮通常在屏幕中心偏下
        tap_positions = [
            (480, 380),   # 中心偏下
            (480, 400),   # 更下
            (350, 380),   # 左侧按钮（取消）
            (610, 380),   # 右侧按钮（确定）
            (480, 350),   # 中心
        ]
        for x, y in tap_positions:
            self.adb.tap(x, y)
            time.sleep(0.8)

    def _handle_login_page(self, timeout: int = None) -> bool:
        """
        处理登录页面
        等待登录页面出现，自动选择登录方式并点击登录

        造梦西游OL登录方式：
        - 账号登录（4399账号）
        - 微信登录
        - 游客登录
        通常会自动使用上次登录方式，只需点击"登录"或"开始游戏"
        """
        if timeout is None:
            timeout = self.relogin_timeout

        logger.info(f"  等待登录页面 (超时 {timeout}s)...")

        if not self.vision:
            # 没有视觉引擎，等待后盲点
            time.sleep(5)
            self._blind_login()
            return True

        start = time.time()
        login_page_found = False

        while time.time() - start < timeout:
            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            # 检测登录页面
            for tmpl_name in ["login_page", "login_button", "start_game_button",
                            "enter_game", "account_login", "wechat_login"]:
                match = self.vision.find_template(shot, tmpl_name, threshold=0.7)
                if match:
                    logger.info(f"  检测到登录界面: {tmpl_name}")
                    login_page_found = True

                    # 根据检测到的元素执行操作
                    if tmpl_name in ("login_button", "start_game_button", "enter_game"):
                        logger.info(f"  点击 {tmpl_name} ({match[0]},{match[1]})")
                        self.adb.tap(match[0], match[1])
                        time.sleep(3)
                        # 等待选服或直接进入
                        if self._handle_server_select():
                            return True
                        # 可能直接进入了主界面
                        return True

                    elif tmpl_name in ("account_login", "wechat_login"):
                        logger.info(f"  点击登录方式: {tmpl_name} ({match[0]},{match[1]})")
                        self.adb.tap(match[0], match[1])
                        time.sleep(2)
                        # 然后找登录按钮
                        continue

                    elif tmpl_name == "login_page":
                        # 在登录页面，找登录按钮
                        for btn_tmpl in ["login_button", "start_game_button", "enter_game"]:
                            btn_match = self.vision.find_template(shot, btn_tmpl, threshold=0.7)
                            if btn_match:
                                logger.info(f"  点击 {btn_tmpl} ({btn_match[0]},{btn_match[1]})")
                                self.adb.tap(btn_match[0], btn_match[1])
                                time.sleep(3)
                                if self._handle_server_select():
                                    return True
                                return True
                        # 没找到按钮，盲点
                        self._blind_login()
                        time.sleep(3)
                        if self._handle_server_select():
                            return True
                        return True

            # 检测是否已经直接进入了主界面（可能自动登录了）
            if self.vision.find_template(shot, "main_ui_home", threshold=0.7):
                logger.info("  已自动登录进入主界面")
                return True

            time.sleep(3)

        if not login_page_found:
            logger.warning("  未检测到登录页面，可能已自动登录或界面变化")
            # 尝试盲点登录
            self._blind_login()
            time.sleep(5)
            return True

        logger.error("  登录页面处理超时")
        return False

    def _handle_server_select(self, timeout: int = 60) -> bool:
        """
        处理选服界面
        如果出现服务器选择界面，自动选择上次服务器并进入
        """
        if not self.vision:
            time.sleep(3)
            return True

        logger.info("  检查是否需要选择服务器...")

        start = time.time()
        while time.time() - start < timeout:
            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            # 检测选服界面
            match = self.vision.find_template(shot, "server_select", threshold=0.7)
            if match:
                logger.info("  检测到选服界面，选择上次服务器...")
                # 通常上次登录的服务器会高亮，直接点击进入
                for btn_tmpl in ["enter_game", "start_game_button", "confirm_button"]:
                    btn_match = self.vision.find_template(shot, btn_tmpl, threshold=0.7)
                    if btn_match:
                        logger.info(f"  点击 {btn_tmpl} 进入游戏")
                        self.adb.tap(btn_match[0], btn_match[1])
                        time.sleep(3)
                        return True
                # 盲点进入
                self.adb.tap(480, 450)
                time.sleep(3)
                return True

            # 没有选服界面，可能直接进入了
            if self.vision.find_template(shot, "main_ui_home", threshold=0.7):
                logger.info("  无需选服，已进入主界面")
                return True

            # 检测是否有"开始游戏"按钮
            for btn_tmpl in ["start_game_button", "enter_game"]:
                btn_match = self.vision.find_template(shot, btn_tmpl, threshold=0.7)
                if btn_match:
                    logger.info(f"  点击 {btn_tmpl}")
                    self.adb.tap(btn_match[0], btn_match[1])
                    time.sleep(3)
                    return True

            time.sleep(2)

        return True  # 超时也返回 True，让后续主界面检测处理

    def _blind_login(self):
        """盲点登录按钮（无视觉引擎时的备选方案）"""
        # 造梦西游OL 登录按钮通常在屏幕中下方
        tap_positions = [
            (480, 400),   # 登录/开始游戏
            (480, 450),   # 更下
            (480, 350),   # 中心
        ]
        for x, y in tap_positions:
            self.adb.tap(x, y)
            time.sleep(1)

    def _wait_for_main_ui(self, timeout: int = 120) -> bool:
        """等待回到游戏主界面"""
        logger.info(f"  等待进入主界面 (超时 {timeout}s)...")

        start = time.time()
        while time.time() - start < timeout:
            # 检查游戏是否还活着
            if not self.is_game_alive():
                logger.warning("  等待主界面时游戏进程消失")
                return False

            shot = self.adb.screenshot()
            if not shot:
                time.sleep(2)
                continue

            if self.vision:
                # 检测主界面
                if self.vision.find_template(shot, "main_ui_home", threshold=0.7):
                    logger.info("  已进入主界面")
                    return True
                # 检测加载中
                if self.vision.find_template(shot, "loading_bar", threshold=0.7):
                    logger.debug("  游戏加载中...")
            else:
                # 无视觉引擎，等待足够长时间后保守判断
                time.sleep(10)
                if self.is_game_alive():
                    logger.info("  游戏仍在运行，假设已进入主界面")
                    return True

            time.sleep(3)

        logger.warning("  等待主界面超时")
        return False

    # ================================================================
    #  健康检查守护线程（整合闪退 + 登录失效）
    # ================================================================

    def health_check_loop(self, on_healthy=None, on_crash=None, stop_event=None):
        """
        健康检查循环（用于后台守护线程）
        同时检测闪退和登录验证失效

        Args:
            on_healthy: 游戏正常时的回调
            on_crash: 游戏闪退/登录失效时的回调
            stop_event: threading.Event，用于停止循环
        """
        logger.info(f"🏥 健康检查守护线程启动 (间隔 {self.health_check_interval}s, "
                   f"登录失效检测间隔 {self.relogin_check_interval}s)")

        check_counter = 0

        while stop_event is None or not stop_event.is_set():
            try:
                check_counter += 1

                # 每次都检查闪退
                if self.is_game_crashed():
                    logger.error("🔴 健康检查: 游戏已闪退")
                    if on_crash:
                        on_crash()
                    if not self.restart_game():
                        logger.error("自动重启失败")
                        if on_crash:
                            on_crash()
                    continue

                # 按配置间隔检查登录失效
                should_check_relogin = (
                    self.relogin_enabled
                    and check_counter % max(1, self.relogin_check_interval // self.health_check_interval) == 0
                )
                if should_check_relogin:
                    if self.is_login_expired():
                        logger.warning("🟡 健康检查: 登录验证失效")
                        if on_crash:
                            on_crash()
                        if not self.relogin():
                            logger.error("重新登录失败，尝试完整重启")
                            self.restart_game()
                        continue

                if on_healthy:
                    on_healthy()

            except Exception as e:
                logger.error(f"健康检查异常: {e}", exc_info=True)

            time.sleep(self.health_check_interval)

        logger.info("健康检查守护线程停止")

    def get_status(self) -> dict:
        """获取当前状态信息"""
        return {
            "package": self.package,
            "alive": self.is_game_alive(),
            "crashed": self.is_game_crashed(),
            "login_expired": self.relogin_enabled and self.is_login_expired(),
            "restart_count": self.restart_count,
            "relogin_count": self.relogin_count,
            "consecutive_crashes": self._consecutive_crashes,
            "consecutive_relogin_failures": self._consecutive_relogin_failures,
            "last_restart_time": self.last_restart_time,
            "last_relogin_time": self.last_relogin_time,
        }
