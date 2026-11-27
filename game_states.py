"""
游戏状态定义
基于造梦西游OL的界面结构定义关键状态和转换
"""

from enum import Enum, auto


class GameState(Enum):
    """游戏状态枚举"""
    UNKNOWN = auto()              # 未知状态
    MAIN_UI = auto()              # 主界面
    SIGN_IN = auto()              # 签到页面
    BOUNTY_BOARD = auto()         # 悬赏榜
    BOUNTY_COMBAT = auto()        # 悬赏战斗中
    DUNGEON_SELECT = auto()       # 副本选择
    DUNGEON_COMBAT = auto()       # 副本战斗中
    DUNGEON_RESULT = auto()       # 副本结算
    DAILY_TASK = auto()           # 日常任务
    SHOP = auto()                 # 商店
    ALLIANCE = auto()             # 联盟
    LOADING = auto()              # 加载中
    DIALOG = auto()               # 对话/弹窗
    # 新增状态
    DRAGON_PALACE = auto()        # 龙宫副本
    PURGATORY = auto()            # 炼狱地图
    REINCARNATION = auto()        # 八道轮回
    MOUNTAIN = auto()             # 爬山（须弥山/不周山）
    FURNACE = auto()              # 炼丹炉
    SWORD_ARRAY = auto()          # 诛仙剑阵界面
    CRASH_DIALOG = auto()        # 崩溃对话框
    LOGIN = auto()                # 登录界面
    LOGIN_EXPIRED = auto()        # 登录验证失效（token过期/被踢/断线）
    RELOGIN = auto()              # 重新登录流程中
    SERVER_SELECT = auto()        # 选服界面


# 状态识别模板映射
# 每个状态对应一个或多个模板图片，用于视觉识别
STATE_TEMPLATES = {
    GameState.MAIN_UI: [
        "main_ui_home",       # 主界面 Home 按钮
        "main_ui_menu",       # 主界面菜单栏
    ],
    GameState.SIGN_IN: [
        "sign_in_title",      # 签到标题
        "sign_in_button",     # 签到按钮
    ],
    GameState.BOUNTY_BOARD: [
        "bounty_board_title", # 悬赏榜标题
        "bounty_accept",      # 接受悬赏按钮
    ],
    GameState.BOUNTY_COMBAT: [
        "bounty_combat_ui",   # 悬赏战斗UI
    ],
    GameState.DUNGEON_SELECT: [
        "dungeon_select_title",
        "dungeon_stage_list",
    ],
    GameState.DUNGEON_COMBAT: [
        "dungeon_combat_ui",
        "skill_button_1",
    ],
    GameState.DUNGEON_RESULT: [
        "dungeon_result_title",
        "dungeon_result_next",
    ],
    GameState.DAILY_TASK: [
        "daily_task_icon",
        "daily_task_list",
    ],
    GameState.SHOP: [
        "shop_title",
    ],
    GameState.ALLIANCE: [
        "alliance_title",
    ],
    GameState.LOADING: [
        "loading_bar",
    ],
    # 新增状态模板
    GameState.DRAGON_PALACE: [
        "dragon_palace_entry",
        "stage_龙宫1",
        "stage_龙宫2",
    ],
    GameState.PURGATORY: [
        "purgatory_entry",
        "purgatory_map",
    ],
    GameState.REINCARNATION: [
        "reincarnation_mountain",
        "badao_entry",
        "reincarnation_entry",
    ],
    GameState.MOUNTAIN: [
        "mountain_entry",
        "xumi_mountain",
        "buzhou_mountain",
    ],
    GameState.FURNACE: [
        "furnace_entry",
        "alchemist_furnace",
    ],
    GameState.SWORD_ARRAY: [
        "sword_array_icon",
        "zhuxian_array",
    ],
    GameState.CRASH_DIALOG: [
        "crash_dialog",
        "anr_dialog",
        "app_error",
    ],
    GameState.LOGIN: [
        "login_button",
        "login_page",
    ],
    GameState.LOGIN_EXPIRED: [
        "login_expired_dialog",
        "relogin_prompt",
        "token_expired",
        "network_disconnected",
        "server_disconnected",
        "kicked_offline",
        "session_timeout",
        "login_failed_retry",
        "server_busy_retry",
    ],
    GameState.RELOGIN: [
        "confirm_relogin",
        "relogin_button",
        "ok_button",
        "retry_button",
    ],
    GameState.SERVER_SELECT: [
        "server_select",
        "enter_game",
        "start_game_button",
    ],
}

# 状态转换图（有限状态机）
# key: 当前状态, value: {触发条件 -> 目标状态}
STATE_TRANSITIONS = {
    GameState.UNKNOWN: {
        "recognize": GameState.MAIN_UI,
    },
    GameState.MAIN_UI: {
        "click_sign_in": GameState.SIGN_IN,
        "click_bounty": GameState.BOUNTY_BOARD,
        "click_dungeon": GameState.DUNGEON_SELECT,
        "click_daily": GameState.DAILY_TASK,
        "click_alliance": GameState.ALLIANCE,
        "click_dragon_palace": GameState.DRAGON_PALACE,
        "click_purgatory": GameState.PURGATORY,
        "click_mountain": GameState.MOUNTAIN,
        "click_furnace": GameState.FURNACE,
    },
    GameState.SIGN_IN: {
        "claim": GameState.MAIN_UI,
        "close": GameState.MAIN_UI,
    },
    GameState.BOUNTY_BOARD: {
        "accept": GameState.BOUNTY_COMBAT,
        "close": GameState.MAIN_UI,
    },
    GameState.BOUNTY_COMBAT: {
        "finish": GameState.BOUNTY_BOARD,
        "timeout": GameState.MAIN_UI,
    },
    GameState.DUNGEON_SELECT: {
        "select_stage": GameState.DUNGEON_COMBAT,
        "select_dragon_palace": GameState.DRAGON_PALACE,
        "select_mountain": GameState.MOUNTAIN,
        "close": GameState.MAIN_UI,
    },
    GameState.DUNGEON_COMBAT: {
        "complete": GameState.DUNGEON_RESULT,
        "fail": GameState.DUNGEON_RESULT,
    },
    GameState.DUNGEON_RESULT: {
        "next": GameState.DUNGEON_SELECT,
        "confirm": GameState.MAIN_UI,
    },
    GameState.DAILY_TASK: {
        "close": GameState.MAIN_UI,
    },
    # 新增状态转换
    GameState.PURGATORY: {
        "select_reincarnation": GameState.REINCARNATION,
        "close": GameState.MAIN_UI,
    },
    GameState.REINCARNATION: {
        "start_battle": GameState.DUNGEON_COMBAT,
        "close": GameState.PURGATORY,
    },
    GameState.MOUNTAIN: {
        "start_battle": GameState.DUNGEON_COMBAT,
        "close": GameState.DUNGEON_SELECT,
    },
    GameState.FURNACE: {
        "select_sword_array": GameState.SWORD_ARRAY,
        "close": GameState.MAIN_UI,
    },
    GameState.SWORD_ARRAY: {
        "upgrade": GameState.SWORD_ARRAY,
        "close": GameState.FURNACE,
    },
    GameState.CRASH_DIALOG: {
        "restart": GameState.LOGIN,
    },
    GameState.LOGIN: {
        "login_success": GameState.MAIN_UI,
        "need_server_select": GameState.SERVER_SELECT,
    },
    # 登录验证失效相关转换
    GameState.LOGIN_EXPIRED: {
        "confirm_relogin": GameState.RELOGIN,
        "confirm_restart": GameState.LOGIN,
    },
    GameState.RELOGIN: {
        "login_success": GameState.MAIN_UI,
        "need_server_select": GameState.SERVER_SELECT,
        "fail_restart": GameState.CRASH_DIALOG,
    },
    GameState.SERVER_SELECT: {
        "enter_game": GameState.MAIN_UI,
    },
}


# 造梦西游OL 日常任务流程定义
# 每日5:00刷新
DAILY_ROUTINE = [
    {
        "name": "每日签到",
        "state": GameState.SIGN_IN,
        "description": "登录领取签到奖励，连续签到有额外奖励",
        "steps": [
            "从主界面进入签到页面",
            "点击签到按钮领取奖励",
            "关闭签到页面返回主界面",
        ],
    },
    {
        "name": "日常任务",
        "state": GameState.DAILY_TASK,
        "description": "击杀指定副本中的怪物，完成日常击杀任务",
        "steps": [
            "从主界面进入日常任务列表",
            "查看任务要求（击杀目标副本和数量）",
            "进入对应副本自动刷怪",
            "完成击杀后返回领取奖励",
        ],
    },
    {
        "name": "悬赏任务",
        "state": GameState.BOUNTY_BOARD,
        "description": "在悬赏榜接取日常任务和悬赏任务，完成后获得金币和经验",
        "steps": [
            "从主界面进入悬赏榜",
            "选择高星级悬赏任务",
            "点击接受任务",
            "进入战斗自动完成",
            "返回悬赏榜领取奖励",
            "重复直到完成所有悬赏",
        ],
    },
    {
        "name": "联盟悬赏",
        "state": GameState.ALLIANCE,
        "description": "优先完成法灵精魄、花篮、剑阵任务，获取真灵合成材料",
        "steps": [
            "从主界面进入联盟",
            "进入联盟悬赏",
            "接取并完成联盟悬赏任务",
            "领取奖励",
        ],
    },
    {
        "name": "自动刷龙宫",
        "state": GameState.DRAGON_PALACE,
        "description": "龙宫是核心升级副本，击杀龙宫BOSS有概率掉落八道轮回石",
        "steps": [
            "从主界面进入副本选择",
            "选择龙宫关卡（龙宫1/龙宫2）",
            "进入战斗，自动释放技能",
            "结算后自动进入下一轮",
            "击杀BOSS获取八道轮回石",
            "循环指定次数",
        ],
    },
    {
        "name": "八道轮回",
        "state": GameState.REINCARNATION,
        "description": "炼狱地图八道轮回山挑战，击败五官王获取轮回石和业力",
        "steps": [
            "从主界面进入炼狱地图",
            "选择八道轮回山关卡",
            "选择挑战的神道（人道/魔道/兽道等）",
            "进入战斗击败五官王",
            "领取轮回石和业力奖励",
            "循环挑战下一个道",
        ],
    },
    {
        "name": "爬山 + 剑阵升阶",
        "state": GameState.MOUNTAIN,
        "description": "须弥山/不周山刷仙气和碎片，配合炼丹炉剑阵自动升阶",
        "steps": [
            "进入副本选择须弥山/不周山",
            "自动战斗刷怪获取仙气和碎片",
            "循环指定次数",
            "打开炼丹炉选择诛仙剑阵",
            "吞噬低阶魂器或消耗法灵精魄升阶",
            "循环升阶直到材料不足",
        ],
    },
    {
        "name": "副本刷怪",
        "state": GameState.DUNGEON_COMBAT,
        "description": "自动刷经验/材料副本，提升战力",
        "steps": [
            "从主界面进入副本选择",
            "选择目标副本（天庭/地府/极北等）",
            "进入战斗，自动释放技能",
            "结算后自动进入下一轮",
            "重复指定次数",
        ],
    },
]

# 常见模拟器 ADB 端口
EMULATOR_PORTS = {
    "MuMu": 7555,       # MuMu 模拟器
    "MuMu12": 16384,    # MuMu12 模拟器
    "LDPlayer": 5555,   # 雷电模拟器
    "LDPlayer2": 5557,  # 雷电模拟器（第二实例）
    "BlueStacks": 5555, # BlueStacks
    "Nox": 62001,       # 夜神模拟器
    "MEmu": 21503,     # 逍遥模拟器
    "Genymotion": 5555, # Genymotion
}

# 造梦西游OL 游戏包名（各渠道）
GAME_PACKAGES = {
    "4399": "com.zmxyol.union",
    "4399_alt": "com.zmxyol.uni",
    "tap": "com.zmxyol.union",
    "huawei": "com.zmxyol.union.huawei",
    "xiaomi": "com.zmxyol.union.xiaomi",
    "oppo": "com.zmxyol.union.oppo",
    "vivo": "com.zmxyol.union.vivo",
}
