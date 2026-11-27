#!/usr/bin/env python3
"""
坐标校准工具
用于校准模拟器分辨率和点击坐标

用法:
  python tools/calibrate.py                  # 交互式校准
  python tools/calibrate.py --test 480,270   # 测试点击指定坐标
  python tools/calibrate.py --screenshot     # 仅截图查看
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import yaml
from adb_controller import ADBController


def load_config():
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def show_screenshot(adb):
    """截图并显示"""
    shot_path = adb.screenshot()
    if not shot_path:
        print("截图失败")
        return

    img = cv2.imread(shot_path)
    if img is None:
        print("无法读取截图")
        return

    h, w = img.shape[:2]
    print(f"截图尺寸: {w}x{h}")

    # 在图上画网格
    for x in range(0, w, w // 10):
        cv2.line(img, (x, 0), (x, h), (0, 255, 0), 1)
    for y in range(0, h, h // 10):
        cv2.line(img, (0, y), (w, y), (0, 255, 0), 1)

    # 标注坐标
    font = cv2.FONT_HERSHEY_SIMPLEX
    for i in range(1, 10):
        x = w * i // 10
        cv2.putText(img, f"x={x}", (x + 2, 15), font, 0.4, (0, 255, 0), 1)
        y = h * i // 10
        cv2.putText(img, f"y={y}", (2, y + 12), font, 0.4, (0, 255, 0), 1)

    cv2.imshow("校准视图 (点击坐标查看, ESC退出)", img)
    print("在窗口中点击可查看坐标，按 ESC 退出")

    def on_click(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            print(f"  点击坐标: ({x}, {y})")

    cv2.setMouseCallback("校准视图 (点击坐标查看, ESC退出)", on_click)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def test_click(adb, x: int, y: int):
    """测试点击指定坐标"""
    print(f"将在 ({x}, {y}) 点击...")
    time.sleep(2)
    adb.tap(x, y)
    print("点击完成")
    time.sleep(1)
    # 截图查看效果
    shot = adb.screenshot()
    if shot:
        print(f"已截图: {shot}")


def main():
    parser = argparse.ArgumentParser(description="坐标校准工具")
    parser.add_argument("--test", type=str, help="测试点击坐标 x,y")
    parser.add_argument("--screenshot", action="store_true", help="仅截图查看")
    args = parser.parse_args()

    config = load_config()
    adb = ADBController(config)

    if not adb.connect():
        print("无法连接 ADB")
        sys.exit(1)

    w, h = adb.get_screen_size()
    print(f"屏幕分辨率: {w}x{h}")

    if args.test:
        x, y = map(int, args.test.split(","))
        test_click(adb, x, y)
    else:
        show_screenshot(adb)


if __name__ == "__main__":
    main()
