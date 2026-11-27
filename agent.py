#!/usr/bin/env python3
"""
造梦西游OL 自动操作 Agent — 主控制器
基于 ADB + OpenCV 的模拟器自动化方案

用法:
  python agent.py --mode full                        # 执行全部日常任务
  python agent.py --mode sign_in                     # 仅签到
  python agent.py --mode bounty                      # 仅悬赏
  python agent.py --mode dungeon                      # 仅副本
  python agent.py --mode dragon_palace                # 自动刷龙宫
  python agent.py --mode dragon_palace --stage 龙宫2 --count 30  # 刷龙宫2 30次
  python agent.py --mode reincarnation               # 八道轮回
  python agent.py --mode climb_mountain              # 爬山+剑阵升阶
  python agent.py --mode climb_mountain --mountain 须弥山 --count 20  # 爬须弥山20次
  python agent.py --mode custom --tasks a,b,c       # 自定义任务序列
  python agent.py --mode monitor                     # 监控模式（仅截图识别状态）
  python agent.py --mode full --watchdog              # 全部任务 + 闪退守护
"""

import argparse
import os
import sys
import time
import threading
import yaml
import logging

from logger import setup_logger
from adb_controller import ADBController
from vision import VisionEngine
from game_states import GameState, STATE_TEMPLATES, DAILY_ROUTINE, EMULATOR_PORTS
from tasks import (
    SignInTask, BountyTask, DungeonTask, DailyCheckTask,
    DragonPalaceTask, ReincarnationTask, ClimbMountainTask
)
from crash_recovery import CrashRecovery


class ZmxyAgent:
    """造梦西游OL 自动操作 Agent"""

    def __init__(self, config_path: str = "config.yaml"):
        # 加载配置
        self.config = self._load_config(config_path)
        self.logger = setup_logger(self.config)

        self.logger.info("=" * 60)
        self.logger.info("🐉 造梦西游OL 自动操作 Agent 启动")
        self.logger.info("=" * 60)

        # 初始化组件
        self.adb = ADBController(self.config)
        self.vision = VisionEngine(
            self.config.get("templates_dir", "templates")
        )

        # 闪退恢复模块
        self.crash_recovery = CrashRecovery(self.adb, self.config)
        # 注入视觉引擎，用于登录失效检测
        self.crash_recovery.set_vision(self.vision)

        # 守护线程
        self._watchdog_thread = None
        self._watchdog_stop = threading.Event()

        # 任务映射
        self.task_map = {
            "sign_in": SignInTask,
            "bounty": BountyTask,
            "dungeon": DungeonTask,
            "daily_check": DailyCheckTask,
            "dragon_palace": DragonPalaceTask,
            "reincarnation": ReincarnationTask,
            "climb_mountain": ClimbMountainTask,
        }

        self.logger.info("Agent 初始化完成")

    def _load_config(self, path: str) -> dict:
        """加载 YAML 配置"""
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def start(self, enable_watchdog: bool = False) -> bool:
        """启动 Agent：连接 ADB + 可选启动守护线程"""
        self.logger.info("正在连接模拟器...")
        if not self.adb.connect():
            self.logger.error("无法连接模拟器，请确认:")
            self.logger.error("  1. 模拟器已启动")
            self.logger.error("  2. ADB 已连接 (adb devices)")
            self.logger.error(f"  常见模拟器端口: {EMULATOR_PORTS}")
            return False

        # 获取屏幕分辨率
        w, h = self.adb.get_screen_size()
        self.logger.info(f"屏幕分辨率: {w}x{h}")

        # 检查游戏是否在运行
        if self.crash_recovery.is_game_alive():
            self.logger.info("✅ 造梦西游OL 正在运行")
        else:
            self.logger.warning("⚠ 造梦西游OL 未运行，尝试启动...")
            if not self.crash_recovery.start_game():
                self.logger.error("无法启动游戏")
                return False
            self.logger.info("游戏已启动，等待加载...")
            time.sleep(10)

        # 启动守护线程
        if enable_watchdog:
            self._start_watchdog()

        return True

    def _start_watchdog(self):
        """启动闪退守护线程"""
        self.logger.info("🐕 闪退守护线程启动中...")
        self._watchdog_stop.clear()
        self._watchdog_thread = threading.Thread(
            target=self.crash_recovery.health_check_loop,
            kwargs={"stop_event": self._watchdog_stop},
            daemon=True
        )
        self._watchdog_thread.start()
        self.logger.info("✅ 守护线程已启动，将自动检测闪退并重登")

    def _stop_watchdog(self):
        """停止守护线程"""
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self._watchdog_stop.set()
            self._watchdog_thread.join(timeout=5)
            self.logger.info("守护线程已停止")

    def run_full(self) -> dict:
        """执行全部日常任务"""
        self.logger.info("📋 执行全部日常任务")
        results = {}
        order = self.config.get("tasks", {}).get("order", [
            "sign_in", "bounty", "daily_check",
            "dragon_palace", "reincarnation", "climb_mountain", "dungeon"
        ])

        for task_name in order:
            # 每个任务前检查游戏是否存活
            if not self.crash_recovery.check_and_recover():
                self.logger.error(f"游戏闪退且恢复失败，跳过 {task_name}")
                results[task_name] = False
                continue

            result = self._run_task(task_name)
            results[task_name] = result
            time.sleep(2)

        self._print_summary(results)
        return results

    def run_task(self, task_name: str) -> bool:
        """执行单个任务"""
        return self._run_task(task_name)

    def run_custom(self, task_names: list) -> dict:
        """执行自定义任务序列"""
        self.logger.info(f"📋 执行自定义任务序列: {task_names}")
        results = {}
        for name in task_names:
            if not self.crash_recovery.check_and_recover():
                self.logger.error(f"游戏闪退且恢复失败，跳过 {name}")
                results[name] = False
                continue
            results[name] = self._run_task(name)
            time.sleep(2)
        self._print_summary(results)
        return results

    def run_monitor(self, duration: int = 60):
        """监控模式：持续截图并识别游戏状态"""
        self.logger.info(f"👁 监控模式启动 (持续 {duration} 秒)")
        start = time.time()
        while time.time() - start < duration:
            shot = self.adb.screenshot()
            if shot:
                state = self._detect_state(shot)
                alive = self.crash_recovery.is_game_alive()
                self.logger.info(f"当前状态: {state.name} | 游戏存活: {alive}")
            time.sleep(3)
        self.logger.info("监控结束")

    def _run_task(self, task_name: str) -> bool:
        """运行指定任务"""
        task_class = self.task_map.get(task_name)
        if not task_class:
            self.logger.error(f"未知任务: {task_name}")
            return False

        # 任务前检查游戏存活
        if not self.crash_recovery.check_and_recover():
            self.logger.error(f"游戏未运行，无法执行 {task_name}")
            return False

        task = task_class(self.adb, self.vision, self.config)
        return task.run()

    def _detect_state(self, screenshot_path: str) -> GameState:
        """检测当前游戏状态"""
        for state, templates in STATE_TEMPLATES.items():
            for tmpl in templates:
                match = self.vision.find_template(screenshot_path, tmpl, threshold=0.75)
                if match:
                    self.logger.debug(f"状态匹配: {state.name} (模板={tmpl}, conf={match[2]:.2f})")
                    return state
        return GameState.UNKNOWN

    def _print_summary(self, results: dict):
        """打印执行摘要"""
        self.logger.info("=" * 60)
        self.logger.info("📊 执行摘要")
        self.logger.info("=" * 60)
        for name, success in results.items():
            status = "✅ 成功" if success else "❌ 失败"
            self.logger.info(f"  {name}: {status}")

        total = len(results)
        success_count = sum(1 for v in results.values() if v)
        self.logger.info(f"  总计: {success_count}/{total} 成功")

        # 闪退恢复统计
        status = self.crash_recovery.get_status()
        self.logger.info(f"  闪退重启次数: {status['restart_count']}")
        self.logger.info(f"  重新登录次数: {status['relogin_count']}")
        self.logger.info("=" * 60)

    def stop(self):
        """停止 Agent"""
        self._stop_watchdog()
        self.logger.info("Agent 停止")


def main():
    parser = argparse.ArgumentParser(
        description="造梦西游OL 自动操作 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python agent.py --mode full                          # 执行全部日常
  python agent.py --mode full --watchdog               # 全部任务 + 闪退守护
  python agent.py --mode sign_in                       # 仅签到
  python agent.py --mode bounty                        # 仅悬赏
  python agent.py --mode dungeon --stage 天庭 --count 5  # 刷天庭副本5次
  python agent.py --mode dragon_palace                 # 自动刷龙宫
  python agent.py --mode dragon_palace --stage 龙宫2 --count 30  # 刷龙宫2 30次
  python agent.py --mode reincarnation                # 八道轮回
  python agent.py --mode climb_mountain               # 爬山+剑阵升阶
  python agent.py --mode climb_mountain --mountain 须弥山 --count 20
  python agent.py --mode custom --tasks sign_in,dragon_palace,climb_mountain
  python agent.py --mode monitor --duration 60         # 监控60秒
        """
    )
    parser.add_argument("--mode", "-m", default="full",
                        choices=["full", "sign_in", "bounty", "dungeon",
                                "daily_check", "dragon_palace", "reincarnation",
                                "climb_mountain", "custom", "monitor"],
                        help="运行模式 (默认: full)")
    parser.add_argument("--tasks", "-t", type=str, default="",
                        help="自定义任务序列，逗号分隔 (custom 模式)")
    parser.add_argument("--stage", type=str, default="",
                        help="副本/龙宫关卡名称")
    parser.add_argument("--count", type=int, default=0,
                        help="刷副本/龙宫/爬山次数")
    parser.add_argument("--mountain", type=str, default="",
                        help="山副本名称（须弥山/不周山）")
    parser.add_argument("--duration", type=int, default=60,
                        help="监控持续时间秒 (monitor 模式)")
    parser.add_argument("--watchdog", action="store_true",
                        help="启用闪退守护线程")
    parser.add_argument("--config", "-c", default="config.yaml",
                        help="配置文件路径")

    args = parser.parse_args()

    # 切换到脚本目录
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    # 创建 Agent
    agent = ZmxyAgent(args.config)

    if not agent.start(enable_watchdog=args.watchdog):
        sys.exit(1)

    try:
        if args.mode == "full":
            agent.run_full()
        elif args.mode == "sign_in":
            agent.run_task("sign_in")
        elif args.mode == "bounty":
            agent.run_task("bounty")
        elif args.mode == "dungeon":
            task = DungeonTask(agent.adb, agent.vision, agent.config)
            if args.stage:
                task.set_params(stage=args.stage)
            if args.count:
                task.set_params(count=args.count)
            task.run()
        elif args.mode == "daily_check":
            agent.run_task("daily_check")
        elif args.mode == "dragon_palace":
            task = DragonPalaceTask(agent.adb, agent.vision, agent.config)
            if args.stage:
                task.set_params(stage=args.stage)
            if args.count:
                task.set_params(count=args.count)
            task.run()
        elif args.mode == "reincarnation":
            task = ReincarnationTask(agent.adb, agent.vision, agent.config)
            if args.count:
                task.set_params(max_rounds=args.count)
            task.run()
        elif args.mode == "climb_mountain":
            task = ClimbMountainTask(agent.adb, agent.vision, agent.config)
            if args.mountain:
                task.set_params(mountain=args.mountain)
            if args.count:
                task.set_params(climb_count=args.count)
            task.run()
        elif args.mode == "custom":
            task_names = [t.strip() for t in args.tasks.split(",") if t.strip()]
            if not task_names:
                print("请指定任务序列，如 --tasks sign_in,dragon_palace,climb_mountain")
                sys.exit(1)
            agent.run_custom(task_names)
        elif args.mode == "monitor":
            agent.run_monitor(args.duration)
    except KeyboardInterrupt:
        print("\n用户中断")
    except Exception as e:
        agent.logger.error(f"运行异常: {e}", exc_info=True)
    finally:
        agent.stop()


if __name__ == "__main__":
    main()
