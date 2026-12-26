<div align="center">

# 📜 更新日志

**astrbot_plugin_mcjava_news · Minecraft: Java Edition 官方更新 / 新闻推送 + AI 总结**

</div>

> 格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## [1.0.1] - 2026-12-26

### ✨ 新增

- 🖼️ 仓库根目录新增 `logo.png`，AstrBot Cloud 插件市场可显示自定义图标
- 📜 新增 `CHANGELOG.md`（就是本文件）
- 📄 `LICENSE`（MIT）
- 🏷️ `metadata.yaml` 补充 `repo`、`social_link`，方便插件市场展示来源

### 💅 文档

- README 全面重做：居中 logo + 徽章，按「功能 / 安装 / 命令 / 配置 / QQ 官方注意 / 目录结构」分区
- 新增「推送长这样」示例，一眼看懂推送格式
- 新增插件 Logo（`assets/logo.svg`、`assets/logo.png`）：等距草方块 + 红色 NEWS 通知徽章 + 像素字 MCJE

### 🔧 变更

- 版本号 `1.0.0` → `1.0.1`

---

## [1.0.0] - 2026-12-26

首个版本 🎉

### ✨ 新增

**数据源**（Mojang 官方启动器内容接口，公开免鉴权）

- `launchercontent.mojang.com/v2/javaPatchNotes.json` —— Java 版更新日志索引（快照 / 预发布版 / 候选版 / 正式版），正文在 `.../v2/javaPatchNotes/*.json`
- `launchercontent.mojang.com/v2/news.json` —— 官方新闻，只取 `newsType` 含 `Java` 的条目

**核心能力**

- ⏱️ 定时检查（默认 5 分钟，可配 1~120 分钟），自动发现新更新 / 新新闻
- 🤖 AI 总结：调用 AstrBot 已配置的对话模型，生成一句概要 + 3~8 条中文要点（snapshot 与 release 分开开关）
- 📨 主动推送：`/mcje_bind` 绑定会话后，通过 `unified_msg_origin` 推送到群聊 / 私聊（qq_official、aiocqhttp 等平台通用）
- 🔗 原文链接：按版本号自动拼 minecraft.net 文章地址；可选附带官方配图
- 🧠 去重 & 基线：首次运行只记录基线不刷屏，之后按条目 id 去重
- 🧾 状态持久化：`data/plugin_data/astrbot_plugin_mcjava_news/state.json`

**指令**

| 指令 | 说明 |
| --- | --- |
| `/mcje_news [release\|snapshot]` | 最新一条 Java 版更新（带完整 AI 总结），默认正式版 |
| `/mcje_list [release\|snapshot] [数量]` | 最近 n 条更新预览（不含 AI 总结，默认正式版 3 条，最多 10 条） |
| `/mcje_article [数量]` | 最新 Java 版官方新闻（带 AI 总结，默认 1 条，最多 3 条） |
| `/mcje_bind` / `/mcje_unbind` | 开启 / 关闭当前会话的自动推送 |
| `/mcje_status` | 查看开关、绑定数、最近检查时间、最新正式版 / 快照 |
| `/mcje_check` | 立即检查并推送新内容 |
| `/mcje_test` | 发一条测试消息，确认能主动送达 |
| `/mcje_help` | 显示帮助（裸 `/mcje` 同效） |

**配置项**

| 配置项 | 默认 | 说明 |
| --- | --- | --- |
| `enabled` | 开 | 启用自动检查与推送 |
| `check_interval_minutes` | 5 | 自动检查间隔（分钟） |
| `watch_snapshot` / `watch_release` / `watch_java_news` | 开 | 要推送的三类内容 |
| `news_limit_per_check` | 3 | 每次检查最多推几条新闻 |
| `llm_provider_id` | 空 | AI 总结用哪个模型（留空跟随会话当前模型） |
| `max_patch_chars` | 12000 | 发给模型的日志正文最大字符数 |
| `summary_prompt_extra` | 空 | 额外追加给模型的提示 |
| `attach_image` | 关 | 推送时附带官方配图 |
| `article_lang` | zh-hans | 原文链接语言（zh-hans / en-us） |

### 🛠️ 兼容

- 同时提供 `config.schema.json`（新版）与 `_conf_schema.json`（旧名）两套配置表单
- 依赖仅 `aiohttp`（AstrBot 自带）

---

[1.0.1]: https://github.com/Lzasn/astrbot_plugin_mcjava_news/releases/tag/v1.0.1
[1.0.0]: https://github.com/Lzasn/astrbot_plugin_mcjava_news/releases/tag/v1.0.0
