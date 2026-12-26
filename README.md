# astrbot_plugin_mcjava_news

Minecraft: **Java Edition** 官方更新 / 官方新闻推送 + AI 总结（AstrBot 插件）。

- 定时抓取 Mojang 官方启动器内容接口（无需鉴权）：
  - `https://launchercontent.mojang.com/v2/javaPatchNotes.json` —— Java 版更新日志（快照 / 预发布版 / 候选版 / 正式版），正文在 `.../v2/javaPatchNotes/*.json`
  - `https://launchercontent.mojang.com/v2/news.json` —— 官方新闻，只取 `newsType` 含 `Java` 的条目
- 发现新条目 → 调用 AstrBot 配置的对话模型生成中文要点总结 → 主动推送到已绑定的会话
- 自带原文链接（minecraft.net 文章地址），可选附带官方配图

## 安装

**方式 A：上传 zip（推荐）**

在 AstrBot WebUI → 插件 → 从文件安装，选择 `astrbot_plugin_mcjava_news.zip`，然后在插件列表重载 / 启用。

**方式 B：放目录**

把 `astrbot_plugin_mcjava_news/` 整个文件夹放进 `AstrBot/data/plugins/`，重启或重载插件。

插件只用到 `aiohttp`（AstrBot 自带依赖），无需额外安装。

## 使用命令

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
| `/mcje_help` | 显示帮助 |

用法示例：

```
/mcje_news                 最新正式版更新（带 AI 总结）
/mcje_news release         最新正式版更新
/mcje_news snapshot        最新快照
/mcje_list                 最近 3 条正式版预览
/mcje_list snapshot 5      最近 5 条快照预览
/mcje_article              最新 Java 版官方新闻（带 AI 总结）
/mcje_article 2            最新 2 条 Java 版官方新闻
```

首次安装后第一次检查只建立基线（记录已有条目），**不会**把历史更新刷屏；之后发现新条目才会推送。

## 配置（WebUI 插件配置页）

| 配置项 | 默认 | 说明 |
| --- | --- | --- |
| `enabled` | 开 | 启用自动检查与推送 |
| `check_interval_minutes` | 5 | 自动检查间隔（分钟，1~120） |
| `watch_snapshot` | 开 | 推送快照 / 预发布版 / 候选版 |
| `watch_release` | 开 | 推送正式版 |
| `watch_java_news` | 开 | 推送 Java 版官方新闻 |
| `news_limit_per_check` | 3 | 每次检查最多推几条新闻 |
| `llm_provider_id` | 空 | AI 总结用哪个对话模型；留空 = 跟随接收会话当前的对话模型（推荐在 WebUI 里直接选一个） |
| `max_patch_chars` | 12000 | 发给模型的日志正文最大字符数 |
| `summary_prompt_extra` | 空 | 额外追加给模型的提示（可选） |
| `attach_image` | 关 | 推送时附带官方配图（有些平台发图会失败，出问题就关掉） |
| `article_lang` | zh-hans | 原文链接的语言（zh-hans / en-us） |

## QQ 官方机器人（qq_official）注意

AstrBot 的 qq_official 适配器支持主动消息，但需要 QQ 侧先放行：

1. 手机 QQ → 群设置 → 群机器人 → 你的机器人 → 机器人设置
2. 打开 **「机器人主动在群聊内发言」**（必开）
3. 建议把「机器人可获取的群聊消息范围」设为「获取群内全部消息」

然后在该群里发 `/mcje_bind`（如收不到指令，@ 机器人再发）。腾讯对群聊主动消息有配额限制，MC 版本更新频率低，正常使用不会超。

## 数据存放

`data/plugin_data/astrbot_plugin_mcjava_news/state.json`：已推送条目的 id、已绑定会话、最新版本号。删掉它 = 重新建立基线（不会补推历史）。

## 声明

社区插件，与 Mojang / Microsoft 无关联。数据来自 Mojang 公开的启动器内容接口，游戏名称与相关素材版权归其权利人所有。
