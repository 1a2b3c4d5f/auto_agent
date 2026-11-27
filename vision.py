"""
视觉识别层
基于 OpenCV 模板匹配识别游戏界面元素
"""

import cv2
import numpy as np
import os
import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class VisionEngine:
    """视觉识别引擎"""

    def __init__(self, templates_dir: str):
        self.templates_dir = templates_dir
        self._template_cache: dict = {}

    def load_template(self, name: str) -> Optional[np.ndarray]:
        """加载模板图片"""
        if name in self._template_cache:
            return self._template_cache[name]

        path = os.path.join(self.templates_dir, f"{name}.png")
        if not os.path.exists(path):
            logger.warning(f"模板图片不存在: {path}")
            return None

        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            logger.error(f"无法读取模板图片: {path}")
            return None

        self._template_cache[name] = img
        logger.debug(f"加载模板: {name} ({img.shape[1]}x{img.shape[0]})")
        return img

    def load_screenshot(self, screenshot_path: str) -> Optional[np.ndarray]:
        """加载截图"""
        if not os.path.exists(screenshot_path):
            logger.error(f"截图文件不存在: {screenshot_path}")
            return None
        img = cv2.imread(screenshot_path, cv2.IMREAD_COLOR)
        if img is None:
            logger.error(f"无法读取截图: {screenshot_path}")
        return img

    def match_template(
        self,
        screenshot: np.ndarray,
        template: np.ndarray,
        threshold: float = 0.8,
        grayscale: bool = True
    ) -> Optional[Tuple[int, int, float]]:
        """
        模板匹配，返回匹配中心坐标和置信度
        Args:
            screenshot: 截图图像
            template: 模板图像
            threshold: 匹配阈值 (0~1)
            grayscale: 是否使用灰度匹配
        Returns:
            (center_x, center_y, confidence) 或 None
        """
        if grayscale:
            screen = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            tmpl = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        else:
            screen = screenshot
            tmpl = template

        # 模板不能大于截图
        h, w = tmpl.shape[:2]
        if h > screen.shape[0] or w > screen.shape[1]:
            logger.warning(f"模板尺寸({w}x{h})大于截图({screen.shape[1]}x{screen.shape[0]})")
            return None

        result = cv2.matchTemplate(screen, tmpl, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            cx = max_loc[0] + w // 2
            cy = max_loc[1] + h // 2
            logger.debug(f"匹配成功: 中心({cx},{cy}) 置信度={max_val:.3f}")
            return (cx, cy, float(max_val))

        logger.debug(f"匹配失败: 最高置信度={max_val:.3f} (阈值={threshold})")
        return None

    def match_multi_scale(
        self,
        screenshot: np.ndarray,
        template: np.ndarray,
        threshold: float = 0.8,
        scales: list = None
    ) -> Optional[Tuple[int, int, float]]:
        """
        多尺度模板匹配，适应不同分辨率
        """
        if scales is None:
            scales = [0.8, 0.9, 1.0, 1.1, 1.2]

        best_match = None
        best_conf = 0

        for scale in scales:
            h, w = template.shape[:2]
            new_w, new_h = int(w * scale), int(h * scale)
            if new_w <= 0 or new_h <= 0:
                continue
            scaled_tmpl = cv2.resize(template, (new_w, new_h))

            match = self.match_template(screenshot, scaled_tmpl, threshold * 0.9)
            if match and match[2] > best_conf:
                best_match = match
                best_conf = match[2]

        return best_match

    def find_template(
        self,
        screenshot_path: str,
        template_name: str,
        threshold: float = 0.8,
        multi_scale: bool = False
    ) -> Optional[Tuple[int, int, float]]:
        """
        便捷方法：截图 + 模板名 -> 匹配结果
        """
        screenshot = self.load_screenshot(screenshot_path)
        if screenshot is None:
            return None

        template = self.load_template(template_name)
        if template is None:
            return None

        if multi_scale:
            return self.match_multi_scale(screenshot, template, threshold)
        return self.match_template(screenshot, template, threshold)

    def find_all(
        self,
        screenshot: np.ndarray,
        template: np.ndarray,
        threshold: float = 0.8
    ) -> list:
        """
        找到所有匹配位置
        Returns: [(x, y, conf), ...]
        """
        screen_gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        tmpl_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        result = cv2.matchTemplate(screen_gray, tmpl_gray, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)

        h, w = tmpl_gray.shape[:2]
        matches = []
        # 非极大值抑制
        for pt in zip(*locations[::-1]):
            cx, cy = pt[0] + w // 2, pt[1] + h // 2
            # 过滤距离过近的重复匹配
            too_close = False
            for mx, my, _ in matches:
                if abs(cx - mx) < w and abs(cy - my) < h:
                    too_close = True
                    break
            if not too_close:
                conf = float(result[pt[1], pt[0]])
                matches.append((cx, cy, conf))

        return matches

    def color_match(
        self,
        screenshot: np.ndarray,
        x: int,
        y: int,
        target_bgr: tuple,
        tolerance: int = 30
    ) -> bool:
        """
        颜色匹配，判断某个像素点是否接近目标颜色
        """
        if y >= screenshot.shape[0] or x >= screenshot.shape[1]:
            return False
        pixel = screenshot[y, x]
        for i in range(3):
            if abs(int(pixel[i]) - int(target_bgr[i])) > tolerance:
                return False
        return True

    def wait_for_template(
        self,
        adb,
        template_name: str,
        timeout: int = 30,
        interval: float = 2.0,
        threshold: float = 0.8
    ) -> Optional[Tuple[int, int, float]]:
        """
        等待模板出现，轮询截图直到匹配或超时
        """
        import time
        start = time.time()
        while time.time() - start < timeout:
            shot_path = adb.screenshot()
            if shot_path:
                match = self.find_template(shot_path, template_name, threshold)
                if match:
                    return match
            time.sleep(interval)
        logger.warning(f"等待模板 {template_name} 超时 ({timeout}s)")
        return None
