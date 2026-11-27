"""
ADB 底层操作封装
负责与 Android 模拟器/设备通信：截图、点击、滑动、按键等
"""

import subprocess
import time
import os
import logging

logger = logging.getLogger(__name__)


class ADBController:
    """ADB 操作控制器"""

    def __init__(self, config: dict):
        self.adb_path = config.get("adb", {}).get("adb_path", "adb")
        self.device = config.get("adb", {}).get("device", "")
        self.screenshot_path = config.get("adb", {}).get("screenshot_path", "/tmp/zmxy_screenshot.png")
        self.action_delay = config.get("adb", {}).get("action_delay", 0.8)
        self.screenshot_delay = config.get("adb", {}).get("screenshot_delay", 1.0)

    def _build_cmd(self, args: list) -> list:
        """构建 ADB 命令"""
        cmd = [self.adb_path]
        if self.device:
            cmd.extend(["-s", self.device])
        cmd.extend(args)
        return cmd

    def _run(self, args: list, timeout: int = 30) -> str:
        """执行 ADB 命令并返回输出"""
        cmd = self._build_cmd(args)
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            if result.returncode != 0:
                logger.error(f"ADB 命令失败: {' '.join(cmd)}\nstderr: {result.stderr}")
            return result.stdout.strip()
        except subprocess.TimeoutExpired:
            logger.error(f"ADB 命令超时: {' '.join(cmd)}")
            return ""
        except FileNotFoundError:
            logger.error(f"未找到 ADB，请确认 adb 在 PATH 中或配置 adb_path")
            raise

    def connect(self) -> bool:
        """连接设备"""
        output = self._run(["devices"])
        if not output:
            return False
        lines = output.split("\n")
        devices = [l.split("\t")[0] for l in lines[1:] if "\tdevice" in l]
        if not devices:
            logger.error("未检测到已连接的设备，请先启动模拟器并确认 ADB 连接")
            return False
        if self.device and self.device not in devices:
            logger.error(f"指定设备 {self.device} 未连接，可用设备: {devices}")
            return False
        if not self.device:
            self.device = devices[0]
            logger.info(f"自动选择设备: {self.device}")
        return True

    def screenshot(self) -> str | None:
        """截取屏幕截图，返回文件路径"""
        # 先截到设备上
        device_path = "/sdcard/zmxy_screenshot.png"
        self._run(["shell", "screencap", "-p", device_path])
        time.sleep(self.screenshot_delay)
        # 拉取到本地
        self._run(["pull", device_path, self.screenshot_path])
        # 清理设备临时文件
        self._run(["shell", "rm", device_path])

        if os.path.exists(self.screenshot_path):
            logger.debug(f"截图成功: {self.screenshot_path}")
            return self.screenshot_path
        logger.error("截图失败")
        return None

    def tap(self, x: int, y: int):
        """点击屏幕坐标"""
        logger.debug(f"点击: ({x}, {y})")
        self._run(["shell", "input", "tap", str(x), str(y)])
        time.sleep(self.action_delay)

    def long_press(self, x: int, y: int, duration: int = 1000):
        """长按"""
        logger.debug(f"长按: ({x}, {y}) {duration}ms")
        self._run(["shell", "input", "swipe", str(x), str(y), str(x), str(y), str(duration)])
        time.sleep(self.action_delay)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: int = 300):
        """滑动"""
        logger.debug(f"滑动: ({x1},{y1}) -> ({x2},{y2}) {duration}ms")
        self._run(["shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(duration)])
        time.sleep(self.action_delay)

    def keyevent(self, keycode: int):
        """发送按键事件"""
        logger.debug(f"按键: {keycode}")
        self._run(["shell", "input", "keyevent", str(keycode)])
        time.sleep(self.action_delay)

    def back(self):
        """返回键"""
        self.keyevent(4)

    def home(self):
        """Home 键"""
        self.keyevent(3)

    def input_text(self, text: str):
        """输入文本"""
        self._run(["shell", "input", "text", text])
        time.sleep(self.action_delay)

    def get_screen_size(self) -> tuple:
        """获取屏幕分辨率"""
        output = self._run(["shell", "wm", "size"])
        # 输出格式: Physical size: 960x540
        try:
            size_str = output.split(":")[1].strip()
            w, h = size_str.split("x")
            return int(w), int(h)
        except (IndexError, ValueError):
            logger.warning("无法获取屏幕分辨率，使用配置默认值")
            return 960, 540

    def is_app_running(self, package: str) -> bool:
        """检查指定应用是否在前台运行"""
        output = self._run(["shell", "dumpsys", "activity", "activities"])
        return f"mResumedActivity" in output and package in output

    def get_foreground_app(self) -> str:
        """获取当前前台应用包名"""
        output = self._run(["shell", "dumpsys", "activity", "activities"])
        if not output:
            return ""
        # 查找 mResumedActivity 行
        for line in output.split("\n"):
            if "mResumedActivity" in line:
                # 格式: mResumedActivity: ActivityRecord{... com.package.name/.Activity}
                parts = line.strip().split()
                for part in parts:
                    if "/" in part and "." in part:
                        return part.split("/")[0]
        return ""

    def get_pid(self, package: str) -> str:
        """获取指定包名的进程 PID"""
        return self._run(["shell", "pidof", package])

    def force_stop(self, package: str):
        """强制停止指定应用"""
        self._run(["shell", "am", "force-stop", package])
        time.sleep(2)

    def start_app(self, package: str, activity: str = None):
        """启动指定应用"""
        if activity:
            self._run(["shell", "am", "start", "-n", f"{package}/{activity}"])
        else:
            self._run(["shell", "monkey", "-p", package,
                      "-c", "android.intent.category.LAUNCHER", "1"])
        time.sleep(3)

    def kill_pid(self, pid: str):
        """通过 PID 杀死进程"""
        self._run(["shell", "kill", "-9", pid.strip()])
        time.sleep(1)

    def is_black_screen(self) -> bool:
        """检测屏幕是否黑屏"""
        import cv2
        import numpy as np
        shot = self.screenshot()
        if not shot:
            return True
        img = cv2.imread(shot)
        if img is None:
            return True
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return np.mean(gray) < 10
