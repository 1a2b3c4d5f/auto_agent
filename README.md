# 造梦西游OL 自动操作 Agent

基于 **Python + ADB + OpenCV** 的模拟器自动化方案，通过截图识别游戏画面、模板匹配判断状态、自动点击/滑动完成日常任务。

## ✨ 功能列表

| 功能 | 模式 | 说明 |
|------|------|------|
| ✅ 每日签到 | `sign_in` | 登录领取签到奖励 |
| ✅ 悬赏任务 | `bounty` | 接取并完成悬赏榜任务 |
| ✅ 日常任务 | `daily_check` | 检查并完成日常击杀任务 |
| ✅ 通用副本 | `dungeon` | 自动刷经验/材料副本 |
| 🐉 **自动刷龙宫** | `dragon_palace` | 刷龙宫副本，获取经验和八道轮回石 |
| ♾ **八道轮回** | `reincarnation` | 炼狱地图八道轮回山挑战，击败五官王 |
| ⛔ **爬山+剑阵升阶** | `climb_mountain` | 须弥山/不周山刷仙气+炼丹炉剑阵自动升阶 |
| 🐕 **闪退自动重登** | `--watchdog` | 守护线程检测闪退，自动重启游戏并登录 |
| 🔑 **登录失效重登** | `--watchdog` | 检测token过期/被踢/断线，自动重新登录 |

## 🔑 登录验证失效重新登录

造梦西游OL 在运行过程中可能出现以下登录验证失效场景：

| 场景 | 表现 | 检测方式 |
|------|------|----------|
| Token过期 | 弹出"登录已失效"提示 | 视觉模板匹配 |
| 网络断开 | 弹出"网络已断开"提示 | 视觉模板匹配 + dumpsys |
| 被踢下线 | 弹出"该账号在其他设备登录" | 视觉模板匹配 |
| 会话超时 | 弹出"会话超时"提示 | 视觉模板匹配 |
| 服务器繁忙 | 弹出"服务器繁忙"提示 | 视觉模板匹配 |
| 微信登录7天失效 | 需要重新授权 | 登录页面检测 |

**重新登录流程：**
1. 检测到登录失效弹窗
2. 点击"确定"/"重新登录"按钮关闭弹窗
3. 等待跳转到登录页面
4. 自动选择登录方式（账号/微信/游客）
5. 点击登录
6. 等待选服界面
7. 选择服务器并进入游戏
8. 等待加载完成回到主界面

如果重新登录失败，自动降级为完整重启游戏。

## 技术架构

```
┌──────────────────────────────────────────────────────┐
│              Agent 主控制器 (状态机)                    │
│  ┌────────┐ ┌────────┐ ┌──────────┐ ┌──────────┐      │
│  │ 签到   │ │ 悬赏   │ │ 日常检查  │ │ 通用副本  │      │
│  └───┬────┘ └───┬────┘ └────┬─────┘ └────┬─────┘      │
│  ┌───┴────┐ ┌───┴────┐ ┌────┴─────┐                    │
│  │龙宫刷怪│ │八道轮回│ │爬山+剑阵 │                    │
│  └───┬────┘ └───┬────┘ └────┬─────┘                    │
│      └──────────┴───────────┘                          │
│         ┌────────────────┐                             │
│         │ 闪退恢复守护线程 │ ←── 后台独立运行             │
│         └───────┬────────┘                             │
│         ┌───────┴────────┐                             │
│         │  ADB 操作层     │                             │
│         │ (截图/点击/滑动) │                             │
│         └───────┬────────┘                             │
│         ┌───────┴────────┐                             │
│         │  视觉识别层     │                             │
│         │ (OpenCV模板匹配) │                             │
│         └────────────────┘                             │
└──────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│  Android 模拟器  │
│  (造梦西游OL)    │
│  com.zmxyol.union│
└─────────────────┘
```

## 核心模块

### 1. `adb_controller.py` — ADB 底层操作封装
- 截图（`adb screencap`）
- 点击/长按/滑动/按键
- 进程检测（`pidof` / `dumpsys`）
- 应用启动/停止
- 黑屏检测

### 2. `vision.py` — 视觉识别层
- OpenCV 模板匹配（`cv2.matchTemplate`）
- 多尺度匹配（适应不同分辨率）
- 多目标匹配（`find_all`）
- 颜色匹配
- 轮询等待模板出现

### 3. `crash_recovery.py` — 闪退检测、自动重登 与 登录失效重登 ⭐
- **进程检测**：通过 `pidof` 检查游戏进程是否存活
- **前台检测**：通过 `dumpsys` 检查游戏是否在前台
- **崩溃对话框检测**：检测 ANR / "已停止" 等系统弹窗
- **自动重启**：强制停止 → 清理弹窗 → 启动游戏 → 等待加载 → 等待登录
- **登录失效检测**：视觉模板匹配检测 token过期/网络断开/被踢下线/会话超时 等弹窗
- **自动重新登录**：关闭失效弹窗 → 处理登录页 → 选服 → 进入游戏
- **降级策略**：重新登录失败自动降级为完整重启
- **守护线程**：后台独立运行，同时检测闪退和登录失效
- **冷却与限流**：防止频繁重启/重登，连续失败超限自动停止

### 4. `game_states.py` — 游戏状态定义
基于造梦西游OL的界面结构定义20+种游戏状态，包括：
- 主界面 / 副本选择 / 战斗中 / 结算页
- 龙宫 / 炼狱 / 八道轮回 / 爬山 / 炼丹炉 / 剑阵
- 崩溃对话框 / 登录界面

### 5. 任务模块 `tasks/`

| 模块 | 文件 | 说明 |
|------|------|------|
| 签到 | `sign_in.py` | 每日签到领奖 |
| 悬赏 | `bounty.py` | 悬赏榜任务 |
| 日常 | `daily_check.py` | 日常击杀任务 |
| 副本 | `dungeon.py` | 通用副本刷怪 |
| **龙宫** | `dragon_palace.py` | 龙宫副本自动刷怪 |
| **八道轮回** | `reincarnation.py` | 八道轮回山挑战 |
| **爬山+剑阵** | `climb_mountain.py` | 爬山 + 炼丹炉剑阵升阶 |

### 6. `agent.py` — Agent 主控制器
- 状态机驱动
- 任务调度
- 闪退守护线程
- 异常恢复

## 快速开始

### 环境要求
- Python 3.8+
- ADB（Android SDK Platform Tools）
- OpenCV（`pip install opencv-python`）
- PyYAML（`pip install pyyaml`）

### 安装
```bash
cd artifacts/zmxy_agent
pip install -r requirements.txt
```

### 配置模拟器
1. 启动模拟器（MuMu / 雷电 / BlueStacks 等）
2. 安装并打开造梦西游OL
3. 确认 ADB 连接：
```bash
adb devices
```
4. 编辑 `config.yaml`，确认游戏包名（4399渠道默认 `com.zmxyol.union`）

### 截取模板图片
首次使用需要截取游戏界面的模板图片：
```bash
python tools/capture_templates.py --list          # 查看所有需要的模板
python tools/capture_templates.py --capture_all   # 依次截取所有模板
python tools/capture_templates.py --capture main_ui_home  # 截取单个模板
```

### 运行 Agent

```bash
# 执行全部日常任务（签到+悬赏+日常+龙宫+八道轮回+爬山+副本）
python agent.py --mode full

# 全部任务 + 闪退守护线程
python agent.py --mode full --watchdog

# 仅签到
python agent.py --mode sign_in

# 仅悬赏任务
python agent.py --mode bounty

# 通用副本刷怪
python agent.py --mode dungeon --stage 天庭 --count 10

# 🐉 自动刷龙宫（默认龙宫1，刷20次）
python agent.py --mode dragon_palace
# 刷龙宫2 30次
python agent.py --mode dragon_palace --stage 龙宫2 --count 30

# ♾ 八道轮回挑战（默认8轮）
python agent.py --mode reincarnation
# 挑战5轮
python agent.py --mode reincarnation --count 5

# ⛰ 爬山+剑阵升阶（默认不周山，爬10次）
python agent.py --mode climb_mountain
# 爬须弥山20次
python agent.py --mode climb_mountain --mountain 须弥山 --count 20

# 自定义任务序列
python agent.py --mode custom --tasks sign_in,dragon_palace,climb_mountain

# 监控模式（仅截图识别状态）
python agent.py --mode monitor --duration 60
```

## 配置说明

### config.yaml 关键配置

```yaml
# ADB 连接
adb:
  device: ""           # 留空自动选择，或指定 "127.0.0.1:7555"
  action_delay: 0.8    # 操作间隔（秒）

# 闪退恢复
crash_recovery:
  package: "com.zmxyol.union"  # 游戏包名
  max_restart_retries: 5       # 最大重启次数
  health_check_interval: 10   # 健康检查间隔（秒）
  max_consecutive_crashes: 10  # 最大连续闪退次数

# 登录验证失效重新登录
relogin:
  enabled: true              # 是否启用登录失效检测
  check_interval: 15         # 检测间隔（秒）
  max_retries: 3             # 重新登录最大尝试次数
  timeout: 180               # 重新登录超时（秒）
  cooldown: 60               # 重新登录冷却时间（秒）
  max_consecutive_failures: 5  # 最大连续重登失败次数

# 龙宫任务
tasks:
  dragon_palace:
    stage: "龙宫1"        # 默认关卡
    count: 20             # 刷怪次数
    use_exp_potion: false # 是否用三倍经验药
    skill_interval: 2.0   # 技能间隔

# 八道轮回
  reincarnation:
    max_rounds: 8         # 最多挑战轮数
    auto_revive: false    # 死亡是否自动复活

# 爬山+剑阵
  climb_mountain:
    mountain: "不周山"    # 山副本
    climb_count: 10       # 爬山次数
    auto_upgrade_sword: true  # 自动升阶剑阵
    upgrade_strategy: "soul_weapon"  # 升阶策略
```

## 目录结构
```
zmxy_agent/
├── README.md                  # 本文件
├── requirements.txt            # Python 依赖
├── config.yaml                 # 配置文件
├── agent.py                    # Agent 主控制器（入口）
├── adb_controller.py           # ADB 底层操作
├── vision.py                   # 视觉识别层
├── crash_recovery.py           # 闪退检测+自动重登+登录失效重登 ⭐
├── game_states.py              # 游戏状态定义
├── logger.py                   # 日志模块
├── tasks/
│   ├── __init__.py
│   ├── base_task.py            # 任务基类
│   ├── sign_in.py              # 签到任务
│   ├── bounty.py               # 悬赏任务
│   ├── dungeon.py              # 通用副本任务
│   ├── daily_check.py          # 日常检查
│   ├── dragon_palace.py        # 🐉 龙宫刷怪 ⭐
│   ├── reincarnation.py        # ♾ 八道轮回 ⭐
│   └── climb_mountain.py       # ⛰ 爬山+剑阵升阶 ⭐
├── templates/                  # 模板图片目录
│   └── .gitkeep
├── logs/                       # 运行日志
│   └── .gitkeep
└── tools/
    ├── capture_templates.py    # 模板截取工具
    └── calibrate.py            # 坐标校准工具
```

## 造梦西游OL 玩法说明

### 龙宫副本
- 前期核心升级副本，推荐八戒/紫霞角色
- 龙宫1是最常用的挂机刷经验点（配合三倍经验药）
- 击杀龙宫BOSS有概率掉落八道轮回石（每天最多10个）

### 八道轮回
- 业力系统核心玩法，角色35级解锁
- 位于炼狱地图中的八道轮回山关卡
- 流程：炼狱地图 → 八道轮回山 → 神道挑战 → 击败五官王
- 分为人道、魔道、兽道等多个道，每道对应一个挑战
- 每天有挑战次数限制

### 爬山与剑阵
- 爬山 = 须弥山/不周山副本，获取仙气和剑阵碎片
- 75级解锁地狱区域后可进入须弥山
- 不周山副本掉落诛仙四剑碎片（40个碎片激活一把仙剑）
- 诛仙剑阵合成：法灵精魄×150 + 诛仙四剑
- 剑阵升级材料：法灵精魄 + 低阶魂器
- 剑阵满阶需约68万经验

## 注意事项
- ⚠️ 本工具仅供学习交流，请勿用于商业用途
- ⚠️ 使用自动化脚本可能违反游戏服务协议，存在封号风险
- ⚠️ 建议在模拟器上使用，避免在正式账号上操作
- ⚠️ 首次使用必须用 `tools/capture_templates.py` 截取模板图片
- ⚠️ 不同模拟器分辨率不同，模板需要匹配你的实际画面
- ⚠️ 技能按钮坐标基于 960×540 分辨率，其他分辨率需校准
- ⚠️ 游戏更新后界面可能变化，需要重新截取模板
