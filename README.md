<div align="center">

<img src="assets/logo.svg" width="148" alt="MCJE News logo" />

# astrbot_plugin_mcjava_news

**Minecraft: Java Edition 官方更新 / 官方新闻推送 + AI 总结**

*「Java 版发新版本了 / 官网发新闻了」→ 自动用中文要点总结 → 推到你群里。*

![version](https://img.shields.io/badge/version-1.0.1-2f6feb?style=flat-square)
![AstrBot](https://img.shields.io/badge/AstrBot-plugin-4c8f2c?style=flat-square)
![python](https://img.shields.io/badge/python-3.12-3776ab?style=flat-square&logo=python&logoColor=white)
![license](https://img.shields.io/badge/license-MIT-green?style=flat-square)

[📜 更新日志](CHANGELOG.md) · [📦 安装](#-安装) · [🎮 命令](#-命令)

</div>

---

## ✨ 它做什么

- 📡 **数据源是 Mojang 官方的启动器内容接口**（免费、公开、无需鉴权）：
  - `launchercontent.mojang.com/v2/javaPatchNotes.json` —— Java 版更新日志（快照 / 预发布版 / 候选版 / 正式版），正文在 `.../v2/javaPatchNotes/*.json`
  - `launchercontent.mojang.com/v2/news.json` —— 官方新闻（只挑 `newsType` 含 `Java` 的）
- 🤖 **AI 总结**：发现新条目 → 调你配置的对话模型 → 出一句话概要和 3~8 条中文要点
- 📨 **主动推送**：推送到所有 `/mcje_bind` 过的群 / 私聊（`qq_official`、`aiocqhttp` 等平台通用）
- 🔗 **原文链接**：每条都带 minecraft.net 原文地址，可选附带官方配图
- 🧠 **去重 & 基线**：首次运行只记录基线，不会把历史更新刷屏；之后按 id 去重

## 📦 安装

**方式 A：上传 zip（推荐）**

AstrBot WebUI → 插件 → 从文件安装 → 选择 `astrbot_plugin_mcjava_news.zip` → 重载 / 启用。

**方式 B：放目录**

```bash
cd AstrBot/data/plugins
git clone https://github.com/Lzasn/astrbot_plugin_mcjava_news.git
```

**方式 C：插件市场**

在插件市场搜索 `astrbot_plugin_mcjava_news`。

> 只用到 `aiohttp`（AstrBot 自带依赖），不用额外装东西。

## 🎮 命令

| 指令 | 说明 |
| --- | --- |
| `/mcje_news [release\|snapshot]` | 获取并展示最新一条 Java 版更新（带完整 AI 总结）；默认正式版 |
| `/mcje_list [release\|snapshot] [数量]` | 快速获取最近 n 条更新预览（不含 AI 总结，默认正式版 3 条，最多 10 条） |
| `/mcje_article [数量]` | 获取最新 Java 版官方新闻（带 AI 总结，默认 1 条，最多 3 条） |
| `/mcje_bind` | 让当前会话接收自动推送（每个群 / 私聊各绑一次） |
| `/mcje_unbind` | 取消当前会话的推送 |
| `/mcje_status` | 查看开关、绑定数、最近检查时间、最新正式版 / 快照 |
| `/mcje_check` | 立即检查并推送新内容 |
| `/mcje_test` | 发一条测试消息，确认能主动送达 |
| `/mcje_help` | 显示帮助（裸 `/mcje` 也可以） |

**用法示例**

```text
/mcje_news                 最新正式版更新（带 AI 总结）
/mcje_news snapshot        最新快照
/mcje_list                 最近 3 条正式版预览
/mcje_list snapshot 5      最近 5 条快照预览
/mcje_article              最新 Java 版官方新闻（带 AI 总结）
/mcje_article 2            最新 2 条 Java 版官方新闻
```

**推送长这样**

```text
🎮 Minecraft: Java Edition 26.4.1
类型：正式版 ｜ 版本：26.4.1
发布时间：2026-12-17 22:36

Java Edition 26.4.1 修复崩溃、洞穴下雨、Realms 等问题。
- 修复部分显卡设备上的游戏崩溃。
- 超过 5GB 的世界现在可以上传到 Realms，同时修复了重置 Realms 世界不正确的问题。
- 应用效果后，最大 FOV 上限设为 135。
- ……

🔗 原文：https://www.minecraft.net/zh-hans/article/minecraft-java-edition-26-4-1
```

## ⚙️ 配置（WebUI 插件配置页）

| 配置项 | 默认 | 说明 |
| --- | --- | --- |
| `enabled` | 开 | 启用自动检查与推送（关掉仍可用 `/mcje_check` 手动检查） |
| `check_interval_minutes` | 5 | 自动检查间隔（分钟，1~120） |
| `watch_snapshot` | 开 | 推送快照 / 预发布版 / 候选版 |
| `watch_release` | 开 | 推送正式版 |
| `watch_java_news` | 开 | 推送 Java 版官方新闻 |
| `news_limit_per_check` | 3 | 每次检查最多推几条新闻 |
| `llm_provider_id` | 空 | AI 总结用哪个对话模型；留空 = 跟随接收会话当前的对话模型（推荐直接在 WebUI 里选一个） |
| `max_patch_chars` | 12000 | 发给模型的日志正文最大字符数 |
| `summary_prompt_extra` | 空 | 额外追加给模型的提示（可选） |
| `attach_image` | 关 | 推送时附带官方配图（有的平台发图会失败，出问题就关掉） |
| `article_lang` | zh-hans | 原文链接的语言（zh-hans / en-us） |

## 💬 QQ 官方机器人（qq_official）注意

AstrBot 的 qq_official 适配器支持主动消息，但需要 QQ 侧先放行：

1. 手机 QQ → 群设置 → 群机器人 → 你的机器人 → 机器人设置
2. 打开 **「机器人主动在群聊内发言」**（必开）
3. 建议把「机器人可获取的群聊消息范围」设为「获取群内全部消息」

然后在该群里发 `/mcje_bind`（收不到指令就 `@机器人` 再发）。

另外 qq_official 的会话标识是 `default:GroupMessage:<group_openid>`，不是 QQ 群号；本插件绑定的是 `unified_msg_origin`，所以**不需要填群号**，每个群自己 `/mcje_bind` 一次就好。

> ⚠️ 重启 AstrBot 后，qq_official 适配器的场景记忆会清空：要等群里再出现任意一条消息（有人说话 / 再发一次 `/mcje_status`），主动推送才会恢复，否则那条推送会被适配器跳过（日志里是 `[QQOfficial] No cached msg_id ... skip`）。

## 🗂️ 数据与目录

```
astrbot_plugin_mcjava_news/
├── main.py              # 插件主体
├── metadata.yaml        # 插件元数据
├── config.schema.json   # 配置表单（新版）
├── _conf_schema.json    # 配置表单（旧名兼容）
├── requirements.txt
├── logo.png             # 插件市场图标（AstrBot Cloud 从仓库根读取）
├── CHANGELOG.md         # 更新日志
├── LICENSE              # MIT
├── assets/logo.svg      # Logo 矢量源
└── README.md
```

运行状态保存在 `data/plugin_data/astrbot_plugin_mcjava_news/state.json`：已推送条目的 id、已绑定会话、最新版本号。删掉它 = 重新建立基线（不会补推历史）。

## 🔧 开发 / 自测

```bash
python -m py_compile main.py
```

## 📄 License

[MIT](LICENSE) © Lzasn

> 社区插件，与 Mojang / Microsoft 无关联。数据来自 Mojang 公开的启动器内容接口，游戏名称与相关素材版权归其权利人所有。
