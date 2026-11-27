#!/usr/bin/env python3
"""
模板图片截取工具
用于截取游戏界面中的关键元素作为模板图片

用法:
  python tools/capture_templates.py                    # 交互式截取
  python tools/capture_templates.py --list             # 列出所有需要的模板
  python tools/capture_templates.py --capture name      # 截取指定模板
  python tools/capture_templates.py --capture_all       # 截取所有模板
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from adb_controller import ADBController
from game_states import STATE_TEMPLATES
import yaml


# 所有需要的模板图片列表
REQUIRED_TEMPLATES = [
    # 主界面
    "main_ui_home",
    "main_ui_menu",
    "menu_button",
    # 签到
    "sign_in_entry",
    "sign_in_button",
    "sign_in_title",
    # 悬赏
    "bounty_entry",
    "bounty_board_title",
    "bounty_accept",
    "bounty_star_3",
    "bounty_star_4",
    "bounty_star_5",
    "bounty_combat_start",
    "bounty_combat_ui",
    # 副本通用
    "dungeon_entry",
    "dungeon_select_title",
    "dungeon_start_button",
    "dungeon_result_title",
    "dungeon_result_next",
    "dungeon_result_confirm",
    "dungeon_result_fail",
    "dungeon_result_win",
    "dungeon_combat_ui",
    "battle_start",
    "combat_start",
    "enter_battle",
    "combat_result",
    "stage_天庭",
    "stage_地府",
    "stage_极北",
    # 龙宫
    "dragon_palace_entry",
    "stage_龙宫1",
    "stage_龙宫2",
    "stage_龙宫",
    # 八道轮回
    "purgatory_entry",
    "purgatory_map",
    "reincarnation_mountain",
    "badao_entry",
    "reincarnation_entry",
    "reincarnation_battle_start",
    "path_human",
    "path_demon",
    "path_beast",
    "path_hungry_ghost",
    "path_hell",
    "path_asura",
    "path_devata",
    "path_brahma",
    # 爬山
    "mountain_entry",
    "xumi_mountain",
    "buzhou_mountain",
    "buzhou_entry",
    "stage_不周山",
    "stage_须弥山",
    # 剑阵升阶
    "furnace_entry",
    "alchemist_furnace",
    "liandanlu_entry",
    "refine_entry",
    "forge_entry",
    "sword_array_icon",
    "zhuxian_array",
    "sword_formation",
    "zhuxian_jianzhen",
    "artifact_tab",
    "treasure_tab",
    "fabao_tab",
    "swallow_button",
    "devour_button",
    "upgrade_button",
    "enhance_button",
    "sword_upgrade",
    "law_essence_upgrade",
    "soul_weapon_green",
    "soul_weapon_white",
    "low_grade_weapon",
    "material_select",
    "confirm_upgrade",
    "upgrade_confirm",
    "swallow_confirm",
    "upgrade_success",
    "level_up_effect",
    "enhance_success",
    "not_enough_material",
    "insufficient_material",
    "material_shortage",
    "max_level_mark",
    "sword_max_level",
    "fully_upgraded",
    # 日常任务
    "daily_task_entry",
    "daily_task_icon",
    "daily_task_list",
    "daily_task_unfinished",
    "daily_task_go",
    # 联盟
    "alliance_entry",
    "alliance_title",
    # 背包/经验药
    "inventory_button",
    "exp_potion_icon",
    "use_button",
    # 通用
    "confirm_button",
    "close_button",
    "next_button",
    "continue_button",
    "reward_confirm",
    "welfare_entry",
    "loading_bar",
    "crash_dialog",
    "anr_dialog",
    "app_error",
    "login_button",
    "login_page",
    "victory_icon",
    "battle_defeat",
    "revive_button",
    "revive_confirm",
    "revive_free",
    "pickup_button",
    "auto_pickup",
    "collect_all",
    "map_entry",
    "hell_entry",
    "lianyu_entry",
    # 登录验证失效相关
    "login_expired_dialog",      # 登录已失效弹窗
    "relogin_prompt",             # 请重新登录提示
    "token_expired",              # token过期提示
    "network_disconnected",       # 网络已断开
    "server_disconnected",        # 与服务器断开连接
    "kicked_offline",             # 被踢下线
    "session_timeout",           # 会话超时
    "login_failed_retry",         # 登录失败请重试
    "server_busy_retry",          # 服务器繁忙请重试
    # 重新登录流程相关
    "confirm_relogin",            # 确认重新登录按钮
    "relogin_button",             # 重新登录按钮
    "ok_button",                  # 确定按钮
    "retry_button",               # 重试按钮
    "start_game_button",          # 开始游戏按钮
    "server_select",              # 选服界面
    "enter_game",                 # 进入游戏按钮
    "account_login",              # 账号登录入口
    "wechat_login",               # 微信登录入口
    "guest_login",                # 游客登录入口
]


def load_config():
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def capture_template(adb, vision, name: str, templates_dir: str):
    """截取单个模板"""
    print(f"\n📷 截取模板: {name}")
    print("  请在模拟器中导航到包含该元素的界面，然后按回车截取...")
    input("  按回车继续 >")

    shot_path = adb.screenshot()
    if not shot_path:
        print("  ❌ 截图失败")
        return False

    # 读取截图
    img = cv2.imread(shot_path)
    if img is None:
        print("  ❌ 无法读取截图")
        return False

    h, w = img.shape[:2]
    print(f"  截图尺寸: {w}x{h}")

    # 显示截图并让用户框选区域
    print("  请在弹出窗口中用鼠标框选模板区域，按回车确认")
    window_name = f"截取模板: {name} (框选后按回车)"
    roi = cv2.selectROI(window_name, img, showCrosshair=True, fromCenter=False)
    cv2.destroyAllWindows()

    if roi == (0, 0, 0, 0):
        print("  ⚠ 未选择区域，跳过")
        return False

    x, y, rw, rh = roi
    template = img[y:y+rh, x:x+rw]
    save_path = os.path.join(templates_dir, f"{name}.png")
    cv2.imwrite(save_path, template)
    print(f"  ✅ 已保存: {save_path} ({rw}x{rh})")
    return True


def main():
    parser = argparse.ArgumentParser(description="模板图片截取工具")
    parser.add_argument("--list", action="store_true", help="列出所有需要的模板")
    parser.add_argument("--capture", type=str, help="截取指定模板")
    parser.add_argument("--capture_all", action="store_true", help="依次截取所有模板")
    args = parser.parse_args()

    config = load_config()
    templates_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                config.get("templates_dir", "templates"))
    os.makedirs(templates_dir, exist_ok=True)

    if args.list:
        print(f"需要 {len(REQUIRED_TEMPLATES)} 个模板图片:")
        for i, name in enumerate(REQUIRED_TEMPLATES, 1):
            exists = "✅" if os.path.exists(os.path.join(templates_dir, f"{name}.png")) else "❌"
            print(f"  {exists} {i:2d}. {name}")
        return

    adb = ADBController(config)
    if not adb.connect():
        print("无法连接 ADB")
        sys.exit(1)

    vision = VisionEngine(templates_dir)

    if args.capture:
        capture_template(adb, vision, args.capture, templates_dir)
    elif args.capture_all:
        print(f"将依次截取 {len(REQUIRED_TEMPLATES)} 个模板")
        print("每个模板会截图后让你框选区域")
        for name in REQUIRED_TEMPLATES:
            existing = os.path.join(templates_dir, f"{name}.png")
            if os.path.exists(existing):
                print(f"  {name} 已存在，跳过 (删除文件可重新截取)")
                continue
            capture_template(adb, vision, name, templates_dir)
        print("\n✅ 所有模板截取完成")
    else:
        # 交互式
        print("交互式截取模式")
        print(f"可用模板: {REQUIRED_TEMPLATES}")
        name = input("输入要截取的模板名: ").strip()
        if name:
            capture_template(adb, vision, name, templates_dir)


if __name__ == "__main__":
    main()
