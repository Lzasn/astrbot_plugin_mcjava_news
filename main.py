# -*- coding: utf-8 -*-
"""Minecraft: Java Edition 官方更新 / 新闻推送 + AI 总结（AstrBot 插件）

数据源（均为 Mojang 官方启动器内容接口，无需鉴权）：
  - https://launchercontent.mojang.com/v2/javaPatchNotes.json   Java 版更新日志索引
  - https://launchercontent.mojang.com/v2/javaPatchNotes/*.json 更新日志正文（HTML）
  - https://launchercontent.mojang.com/v2/news.json             官方新闻（只取 newsType 含 Java 的）

用法：
  /mcje_news [release|snapshot]            最新一条 Java 版更新（带完整 AI 总结）
  /mcje_list [release|snapshot] [数量]     最近 n 条更新预览（不含 AI 总结）
  /mcje_article [数量]                     最新 Java 版官方新闻（带 AI 总结）
  /mcje_bind                               让当前会话接收自动推送
  /mcje_unbind                             取消本会话的推送
  /mcje_status                             查看状态
  /mcje_check                              立即检查并推送新内容
  /mcje_test                               发一条测试消息
  /mcje_help                               显示帮助
"""

from __future__ import annotations

import asyncio
import html
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import aiohttp

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.star import Context, Star

try:  # AstrBot >= 4.30.0
    from astrbot.api.util import get_astrbot_data_path
except Exception:  # pragma: no cover - older AstrBot
    from astrbot.core.utils.astrbot_path import get_astrbot_data_path

PLUGIN_NAME = "astrbot_plugin_mcjava_news"

PATCH_NOTES_URL = "https://launchercontent.mojang.com/v2/javaPatchNotes.json"
NEWS_URL = "https://launchercontent.mojang.com/v2/news.json"
CONTENT_BASE = "https://launchercontent.mojang.com/v2/"
IMAGE_BASE = "https://launchercontent.mojang.com"
CN_TZ = timezone(timedelta(hours=8))

PATCH_PROMPT = (
    "你是一名 Minecraft 中文资讯编辑。下面是一篇 Minecraft: Java Edition 的官方更新日志。"
    "请用简体中文写一份摘要，要求：\n"
    "1. 第一行是一句 30 字以内的概要，直接写内容，不要加任何前缀标签或标题；\n"
    "2. 然后用 3~8 条要点（每条以「- 」开头）列出：新增内容、机制改动、重要修复；\n"
    "3. 专有名词（方块、生物、物品、机制）保留英文原名，必要时括号注中文；\n"
    "4. 只依据原文，不要编造，不要寒暄，不要重复标题。输出纯文本，不要用 Markdown 标题。"
)
NEWS_PROMPT = (
    "你是一名 Minecraft 中文资讯编辑。下面是一篇 Minecraft: Java Edition 官方新闻的标题和简介。"
    "请用简体中文写 2~3 句摘要，说清这篇新闻讲了什么。只依据给定内容，不要编造，不要寒暄。"
)

HELP_TEXT = (
    "🧩 MC Java 更新推送 指令：\n"
    "/mcje_news [release|snapshot] —— 最新一条 Java 版更新（带完整 AI 总结）\n"
    "/mcje_list [release|snapshot] [数量] —— 最近 n 条更新预览（不含 AI 总结，默认正式版 3 条）\n"
    "/mcje_article [数量] —— 最新 Java 版官方新闻（带 AI 总结）\n"
    "/mcje_bind —— 让本会话接收自动推送\n"
    "/mcje_unbind —— 取消本会话的推送\n"
    "/mcje_status —— 查看状态\n"
    "/mcje_check —— 立即检查并推新内容\n"
    "/mcje_test —— 发一条测试消息\n"
    "/mcje_help —— 显示本帮助"
)


# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------
def _strip_html(raw: str) -> str:
    """把官方更新日志的 HTML 转成纯文本。"""
    if not raw:
        return ""
    text = str(raw)
    text = re.sub(r"(?i)<(?:br|/p|/div|/li|/tr|/h[1-6])[^>]*>", "\n", text)
    text = re.sub(r"(?i)<li[^>]*>", "\n- ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _fmt_time(iso: str) -> str:
    """ISO 时间 -> 北京时间字符串。"""
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(iso)[:16]


def _fmt_ts(ts: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ts), CN_TZ).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "—"


def article_link(entry: dict, lang: str = "zh-hans") -> str:
    """根据更新日志条目拼出 minecraft.net 原文链接。"""
    version = str(entry.get("version") or "")
    etype = str(entry.get("type") or "snapshot")
    eid = str(entry.get("id") or "")
    if re.fullmatch(r"\d{2}w\d{2}[a-z]", version):
        # 老式快照：25w45a -> minecraft-snapshot-25w45a
        slug = f"minecraft-snapshot-{version}"
    elif re.fullmatch(r"[0-9a-z]+(?:-[0-9a-z]+)+", eid) and not re.fullmatch(r"[0-9a-f]{32}", eid):
        # 新式 id 本身就是 slug：26-4-1 / 26-4-snapshot-9 / 26-4-1-release-candidate-4
        slug = f"minecraft-java-edition-{eid}" if etype == "release" else f"minecraft-{eid}"
    else:
        s = (
            version.replace(".", "-")
            .replace("-rc-", "-release-candidate-")
            .replace("-pre-", "-pre-release-")
        )
        slug = f"minecraft-java-edition-{s}" if etype == "release" else f"minecraft-{s}"
    return f"https://www.minecraft.net/{lang}/article/{slug}"


# --------------------------------------------------------------------------
# 插件主体
# --------------------------------------------------------------------------
class MCJavaNews(Star):
    """Minecraft: Java Edition 官方更新 / 新闻推送 + AI 总结"""

    def __init__(self, context: Context, config: Any = None):
        super().__init__(context)
        self.config: dict = config if config else {}
        self._state: dict[str, Any] = {}
        self._state_file: Optional[Path] = None
        self._data_dir: Optional[Path] = None
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self._session: Optional[aiohttp.ClientSession] = None

    # ---------------- lifecycle ----------------
    async def initialize(self):
        try:
            base = Path(get_astrbot_data_path())
        except Exception as exc:  # pragma: no cover
            logger.warning(f"[{PLUGIN_NAME}] 获取数据目录失败，回退到插件目录: {exc!r}")
            base = Path(__file__).resolve().parent
        self._data_dir = base / "plugin_data" / PLUGIN_NAME
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:  # pragma: no cover
            logger.warning(f"[{PLUGIN_NAME}] 创建数据目录失败: {exc!r}")
        self._state_file = self._data_dir / "state.json"
        self._load_state()
        if self._cfg_bool("enabled", True):
            self._task = asyncio.create_task(self._poll_loop(), name=f"{PLUGIN_NAME}-poll")
        logger.info(f"[{PLUGIN_NAME}] 已加载，数据目录: {self._data_dir}")

    async def terminate(self):
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
        if self._session and not self._session.closed:
            await self._session.close()

    # ---------------- config helpers ----------------
    def _cfg_bool(self, key: str, default: bool) -> bool:
        v = self.config.get(key, default)
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ("1", "true", "yes", "on", "是")
        if v is None:
            return default
        return bool(v)

    def _cfg_int(self, key: str, default: int, lo: Optional[int] = None, hi: Optional[int] = None) -> int:
        try:
            v = int(self.config.get(key, default))
        except Exception:
            v = default
        if lo is not None:
            v = max(lo, v)
        if hi is not None:
            v = min(hi, v)
        return v

    # ---------------- state ----------------
    def _load_state(self):
        data: dict[str, Any] = {}
        try:
            if self._state_file and self._state_file.exists():
                loaded = json.loads(self._state_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
        except Exception as exc:
            logger.warning(f"[{PLUGIN_NAME}] 读取状态文件失败，将重新建立: {exc!r}")
        data.setdefault("initialized", False)
        for k in ("seen_patch_ids", "seen_news_ids"):
            if not isinstance(data.get(k), list):
                data[k] = []
        if not isinstance(data.get("targets"), dict):
            data["targets"] = {}
        data.setdefault("latest_release", None)
        data.setdefault("latest_snapshot", None)
        data.setdefault("last_check", None)
        self._state = data

    def _save_state(self):
        if not self._state_file:
            return
        try:
            tmp = self._state_file.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._state_file)
        except Exception as exc:  # pragma: no cover
            logger.warning(f"[{PLUGIN_NAME}] 写入状态文件失败: {exc!r}")

    # ---------------- http ----------------
    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"User-Agent": "AstrBot-mcjava-news/1.0"},
            )
        return self._session

    async def _get_json(self, url: str) -> Any:
        session = await self._http()
        async with session.get(url) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    # ---------------- polling ----------------
    async def _poll_loop(self):
        await asyncio.sleep(10)
        while True:
            try:
                if self._cfg_bool("enabled", True):
                    await self.run_check()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.error(f"[{PLUGIN_NAME}] 自动检查出错: {exc!r}")
            await asyncio.sleep(self._cfg_int("check_interval_minutes", 5, 1, 1440) * 60)

    async def run_check(self, only_umo: Optional[str] = None) -> dict[str, Any]:
        """抓取两个数据源，把没见过的条目推出去。

        only_umo 不为空时只推送到该会话（否则推给所有已绑定会话）。
        """
        async with self._lock:
            stats: dict[str, Any] = {
                "new_patches": 0,
                "new_news": 0,
                "pushed": 0,
                "first_run": False,
                "errors": [],
            }
            try:
                patch_doc = await self._get_json(PATCH_NOTES_URL)
                patch_entries = patch_doc.get("entries", []) if isinstance(patch_doc, dict) else []
            except Exception as exc:
                logger.error(f"[{PLUGIN_NAME}] 拉取 javaPatchNotes 失败: {exc!r}")
                stats["errors"].append(f"javaPatchNotes: {exc!r}")
                patch_entries = []
            try:
                news_doc = await self._get_json(NEWS_URL)
                news_entries = news_doc.get("entries", []) if isinstance(news_doc, dict) else []
            except Exception as exc:
                logger.error(f"[{PLUGIN_NAME}] 拉取 news 失败: {exc!r}")
                stats["errors"].append(f"news: {exc!r}")
                news_entries = []
            if not patch_entries and not news_entries:
                return stats

            seen_patch = {str(x) for x in self._state.get("seen_patch_ids", [])}
            seen_news = {str(x) for x in self._state.get("seen_news_ids", [])}

            # 首次运行：只记录基线，不推历史
            if not self._state.get("initialized"):
                for e in patch_entries:
                    seen_patch.add(str(e.get("id")))
                for e in news_entries:
                    seen_news.add(str(e.get("id")))
                self._state["seen_patch_ids"] = sorted(seen_patch)
                self._state["seen_news_ids"] = sorted(seen_news)
                self._update_latest(patch_entries)
                self._state["initialized"] = True
                self._state["last_check"] = int(time.time())
                self._save_state()
                stats["first_run"] = True
                logger.info(
                    f"[{PLUGIN_NAME}] 首次运行：记录基线 {len(seen_patch)} 条更新日志 / {len(seen_news)} 条新闻，不推送历史内容"
                )
                return stats

            targets = [only_umo] if only_umo else list(self._state.get("targets", {}).keys())
            watch_snapshot = self._cfg_bool("watch_snapshot", True)
            watch_release = self._cfg_bool("watch_release", True)
            watch_news = self._cfg_bool("watch_java_news", True)

            # ---- Java 版更新日志 ----
            new_patches = [e for e in patch_entries if str(e.get("id")) not in seen_patch]
            new_patches.sort(key=lambda e: str(e.get("date") or ""))
            for e in new_patches:
                seen_patch.add(str(e.get("id")))
                etype = str(e.get("type") or "snapshot")
                if etype == "release" and not watch_release:
                    continue
                if etype != "release" and not watch_snapshot:
                    continue
                stats["new_patches"] += 1
                if not targets:
                    continue
                try:
                    text, img = await self._compose_patch(e)
                except Exception as exc:
                    logger.error(f"[{PLUGIN_NAME}] 生成更新摘要失败 {e.get('version')}: {exc!r}")
                    stats["errors"].append(f"patch {e.get('version')}: {exc!r}")
                    continue
                stats["pushed"] += await self._broadcast(text, img, targets)

            # ---- Java 版官方新闻 ----
            new_news = [
                e
                for e in news_entries
                if str(e.get("id")) not in seen_news
                and "Java" in (e.get("newsType") or [])
            ]
            new_news.sort(key=lambda e: str(e.get("date") or ""))
            for e in new_news:
                seen_news.add(str(e.get("id")))
            stats["new_news"] = len(new_news)
            if watch_news and targets and new_news:
                limit = self._cfg_int("news_limit_per_check", 3, 1, 20)
                for e in new_news[-limit:]:
                    try:
                        text, img = await self._compose_news(e)
                    except Exception as exc:
                        logger.error(f"[{PLUGIN_NAME}] 生成新闻摘要失败 {e.get('title')}: {exc!r}")
                        stats["errors"].append(f"news {e.get('title')}: {exc!r}")
                        continue
                    stats["pushed"] += await self._broadcast(text, img, targets)

            self._state["seen_patch_ids"] = sorted(seen_patch)
            self._state["seen_news_ids"] = sorted(seen_news)
            self._update_latest(patch_entries)
            self._state["last_check"] = int(time.time())
            self._save_state()
            return stats

    def _update_latest(self, entries: list):
        for etype, key in (("release", "latest_release"), ("snapshot", "latest_snapshot")):
            arr = [e for e in entries if str(e.get("type")) == etype]
            if not arr:
                continue
            e = max(arr, key=lambda x: str(x.get("date") or ""))
            self._state[key] = {
                "version": e.get("version"),
                "title": e.get("title"),
                "date": e.get("date"),
                "id": e.get("id"),
            }

    # ---------------- LLM ----------------
    async def _resolve_provider_id(self, umo: Optional[str]) -> Optional[str]:
        pid = str(self.config.get("llm_provider_id") or "").strip()
        if pid:
            return pid
        try:
            if not umo:
                tg = list(self._state.get("targets", {}).keys())
                umo = tg[0] if tg else None
            if umo:
                pid = await self.context.get_current_chat_provider_id(umo=umo)
            if not pid:
                pid = await self.context.get_current_chat_provider_id()
            return pid or None
        except Exception as exc:
            logger.warning(f"[{PLUGIN_NAME}] 获取模型提供商失败: {exc!r}")
            return None

    async def _summarize(self, prompt: str, umo: Optional[str] = None) -> Optional[str]:
        pid = await self._resolve_provider_id(umo)
        if not pid:
            logger.warning(f"[{PLUGIN_NAME}] 未找到可用的对话模型，跳过 AI 总结")
            return None
        try:
            resp = await self.context.llm_generate(chat_provider_id=pid, prompt=prompt)
            text = (getattr(resp, "completion_text", None) or "").strip()
            return text or None
        except Exception as exc:
            logger.error(f"[{PLUGIN_NAME}] 调用模型失败: {exc!r}")
            return None

    # ---------------- message composing ----------------
    async def _compose_patch(self, entry: dict) -> tuple[str, Optional[str]]:
        title = str(entry.get("title") or "").strip()
        version = str(entry.get("version") or "").strip()
        etype = str(entry.get("type") or "snapshot")
        if etype == "release":
            type_cn = "正式版"
        elif "-rc-" in version:
            type_cn = "候选版"
        elif "-pre-" in version:
            type_cn = "预发布版"
        else:
            type_cn = "快照"

        body_html = ""
        cp = entry.get("contentPath")
        if cp:
            try:
                content = await self._get_json(CONTENT_BASE + str(cp))
                if isinstance(content, dict):
                    body_html = str(content.get("body") or "")
            except Exception as exc:
                logger.warning(f"[{PLUGIN_NAME}] 拉取更新日志正文失败 {cp}: {exc!r}")
        body = _strip_html(body_html) or str(entry.get("shortText") or "")
        max_chars = self._cfg_int("max_patch_chars", 12000, 800, 60000)
        extra = str(self.config.get("summary_prompt_extra") or "").strip()
        prompt = (
            f"{PATCH_PROMPT}\n" + (f"{extra}\n" if extra else "") +
            f"\n标题：{title}\n版本：{version}\n类型：{etype}\n发布日期：{entry.get('date')}\n\n正文：\n{body[:max_chars]}"
        )
        summary = await self._summarize(prompt)
        if not summary:
            excerpt = body[:600].strip() + ("…" if len(body) > 600 else "")
            summary = f"（AI 总结不可用，以下为原文摘录）\n{excerpt}"

        link = article_link(entry, str(self.config.get("article_lang") or "zh-hans"))
        lines = [
            f"🎮 {title}",
            f"类型：{type_cn} ｜ 版本：{version}",
            f"发布时间：{_fmt_time(str(entry.get('date') or ''))}",
            "",
            summary,
            "",
            f"🔗 原文：{link}",
        ]
        img = None
        if self._cfg_bool("attach_image", False):
            image = entry.get("image")
            if isinstance(image, dict) and image.get("url"):
                u = str(image["url"])
                img = IMAGE_BASE + u if u.startswith("/") else u
        return "\n".join(lines), img

    async def _compose_news(self, entry: dict) -> tuple[str, Optional[str]]:
        title = str(entry.get("title") or "").strip()
        desc = str(entry.get("text") or "").strip()
        link = str(entry.get("readMoreLink") or "").strip()
        date = str(entry.get("date") or "")[:10]
        extra = str(self.config.get("summary_prompt_extra") or "").strip()
        prompt = (
            f"{NEWS_PROMPT}\n" + (f"{extra}\n" if extra else "") +
            f"\n标题：{title}\n日期：{date}\n简介：{desc}"
        )
        summary = await self._summarize(prompt) if desc else None
        if not summary:
            summary = desc or "（暂无摘要）"
        parts = [f"📰 {title}", f"🕒 {date}", "", summary, ""]
        if link:
            parts.append(f"🔗 原文：{link}")
        img = None
        if self._cfg_bool("attach_image", False):
            image = entry.get("newsPageImage")
            if isinstance(image, dict) and image.get("url"):
                u = str(image["url"])
                img = IMAGE_BASE + u if u.startswith("/") else u
        return "\n".join(parts).strip(), img

    # ---------------- sending ----------------
    async def _send_text(self, umo: str, text: str, image_url: Optional[str] = None) -> bool:
        try:
            chain = MessageChain().message(text)
            if image_url:
                chain = chain.url_image(image_url)
            await self.context.send_message(umo, chain)
            return True
        except Exception as exc:
            logger.error(f"[{PLUGIN_NAME}] 推送到 {umo} 失败: {exc!r}")
            return False

    async def _broadcast(self, text: str, image_url: Optional[str], targets: list) -> int:
        sent = 0
        for umo in targets:
            if await self._send_text(umo, text, image_url):
                sent += 1
        return sent

    # ---------------- status ----------------
    def _status_text(self) -> str:
        s = self._state
        r = s.get("latest_release") or {}
        sn = s.get("latest_snapshot") or {}
        lines = [
            "📊 MC Java 更新推送 状态",
            f"自动检查：{'开启' if self._cfg_bool('enabled', True) else '关闭'}（每 {self._cfg_int('check_interval_minutes', 5)} 分钟）",
            f"监听：快照 {'✓' if self._cfg_bool('watch_snapshot', True) else '✗'} ｜ 正式版 {'✓' if self._cfg_bool('watch_release', True) else '✗'} ｜ Java 新闻 {'✓' if self._cfg_bool('watch_java_news', True) else '✗'}",
            f"已绑定会话：{len(s.get('targets', {}))} 个",
            f"最近检查：{_fmt_ts(s.get('last_check')) if s.get('last_check') else '—'}",
            f"最新正式版：{r.get('version') or '—'}",
            f"最新快照：{sn.get('version') or '—'}",
            f"AI 总结模型：{self.config.get('llm_provider_id') or '（跟随会话当前模型）'}",
        ]
        return "\n".join(lines)

    # ---------------- commands ----------------
    @staticmethod
    def _parse_args(event: AstrMessageEvent) -> list:
        raw = (event.message_str or "").strip().lstrip("/").strip()
        if not raw:
            return []
        return raw.split()[1:]

    @staticmethod
    def _pick_entries(entries: list, kind: str) -> list:
        """按类型筛选并按日期倒序。kind: release / snapshot / all"""
        k = (kind or "release").strip().lower()
        if k in ("snapshot", "snap", "snapshots", "快照"):
            arr = [e for e in entries if str(e.get("type")) == "snapshot"]
        elif k in ("release", "releases", "正式版", "正式"):
            arr = [e for e in entries if str(e.get("type")) == "release"]
        else:
            arr = list(entries)
        arr.sort(key=lambda e: str(e.get("date") or ""), reverse=True)
        return arr

    @filter.command("mcje")
    async def mcje(self, event: AstrMessageEvent):
        """MC Java 更新推送：/mcje_help 查看全部指令"""
        yield event.plain_result(HELP_TEXT)

    @filter.command("mcje_help")
    async def mcje_help(self, event: AstrMessageEvent):
        """查看 MC Java 更新推送插件指令"""
        yield event.plain_result(HELP_TEXT)

    @filter.command("mcje_news")
    async def mcje_news(self, event: AstrMessageEvent):
        """/mcje_news [release|snapshot]  获取最新一条 Java 版更新（带完整 AI 总结）"""
        args = self._parse_args(event)
        kind = args[0].lower() if args else "release"
        kind_cn = "快照" if kind.startswith("snap") or kind == "快照" else "正式版"
        try:
            doc = await self._get_json(PATCH_NOTES_URL)
            entries = doc.get("entries", []) if isinstance(doc, dict) else []
            arr = self._pick_entries(entries, kind)
            if not arr:
                yield event.plain_result("❌ 没有拿到对应的更新日志。用法：/mcje_news [release|snapshot]")
                return
            text, img = await self._compose_patch(arr[0])
            chain = MessageChain().message(text)
            if img:
                chain = chain.url_image(img)
            yield event.chain_result(chain.chain)
        except Exception as exc:
            yield event.plain_result(f"❌ 获取最新{kind_cn}更新失败：{exc!r}")

    @filter.command("mcje_list")
    async def mcje_list(self, event: AstrMessageEvent):
        """/mcje_list [release|snapshot] [数量]  快速获取最近 n 条更新预览（不含 AI 总结）"""
        args = self._parse_args(event)
        kind = "release"
        count = 3
        if args:
            if args[0].isdigit():
                count = int(args[0])
            else:
                kind = args[0].lower()
                if len(args) > 1 and args[1].isdigit():
                    count = int(args[1])
        count = max(1, min(10, count))
        kind_cn = "快照" if kind.startswith("snap") or kind == "快照" else "正式版"
        try:
            doc = await self._get_json(PATCH_NOTES_URL)
            entries = doc.get("entries", []) if isinstance(doc, dict) else []
            arr = self._pick_entries(entries, kind)[:count]
            if not arr:
                yield event.plain_result("❌ 没有拿到对应的更新日志。用法：/mcje_list [release|snapshot] [数量]")
                return
            lang = str(self.config.get("article_lang") or "zh-hans")
            lines = [f"📋 Minecraft Java 版更新（{kind_cn}，最近 {len(arr)} 条）"]
            for i, e in enumerate(arr, 1):
                lines.append(f"{i}. {e.get('title')}")
                lines.append(f"   {str(e.get('date') or '')[:10]} ｜ {article_link(e, lang)}")
            yield event.plain_result("\n".join(lines))
        except Exception as exc:
            yield event.plain_result(f"❌ 获取更新列表失败：{exc!r}")

    @filter.command("mcje_article")
    async def mcje_article(self, event: AstrMessageEvent):
        """/mcje_article [数量]  获取最新 Java 版官方新闻（带完整 AI 总结，默认 1 条，最多 3 条）"""
        args = self._parse_args(event)
        count = int(args[0]) if args and args[0].isdigit() else 1
        count = max(1, min(3, count))
        try:
            doc = await self._get_json(NEWS_URL)
            entries = doc.get("entries", []) if isinstance(doc, dict) else []
            news = [x for x in entries if "Java" in (x.get("newsType") or [])]
            news.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
            news = news[:count]
            if not news:
                yield event.plain_result("❌ 没有拿到 Java 版新闻数据，稍后再试。")
                return
            for e in news:
                text, img = await self._compose_news(e)
                chain = MessageChain().message(text)
                if img:
                    chain = chain.url_image(img)
                yield event.chain_result(chain.chain)
        except Exception as exc:
            yield event.plain_result(f"❌ 获取 Java 版新闻失败：{exc!r}")

    @filter.command("mcje_bind")
    async def mcje_bind(self, event: AstrMessageEvent):
        """让当前会话接收 Minecraft Java 版更新 / 新闻的自动推送"""
        umo = event.unified_msg_origin
        targets = self._state.setdefault("targets", {})
        gid = ""
        try:
            gid = str(event.get_group_id() or "")
        except Exception:
            gid = ""
        targets[umo] = {"bound_at": int(time.time()), "name": gid or str(event.get_sender_name() or "")}
        self._save_state()
        yield event.plain_result(
            f"✅ 本会话已绑定 Minecraft Java 版更新推送（当前共 {len(targets)} 个会话）。\n"
            "新快照 / 正式版 / Java 官方新闻会带 AI 总结推送到这里。"
        )

    @filter.command("mcje_unbind")
    async def mcje_unbind(self, event: AstrMessageEvent):
        """取消当前会话的 Minecraft Java 版更新推送"""
        umo = event.unified_msg_origin
        targets = self._state.setdefault("targets", {})
        if umo in targets:
            targets.pop(umo, None)
            self._save_state()
            yield event.plain_result("✅ 已取消本会话的 Minecraft 更新推送。")
        else:
            yield event.plain_result("本会话还没绑定推送。发送 /mcje_bind 绑定。")

    @filter.command("mcje_status")
    async def mcje_status(self, event: AstrMessageEvent):
        """查看 Minecraft Java 版更新推送插件状态"""
        yield event.plain_result(self._status_text())

    @filter.command("mcje_check")
    async def mcje_check(self, event: AstrMessageEvent):
        """立即检查一次 Java 版更新 / 新闻并推送新内容"""
        stats = await self.run_check()
        targets = self._state.get("targets", {})
        if stats.get("first_run"):
            msg = "首次运行：已记录当前更新日志与新闻作为基线，不推送历史内容；之后发现新条目才会推送。"
        else:
            msg = (
                f"检查完成：新增版本更新 {stats.get('new_patches', 0)} 条，"
                f"新增 Java 新闻 {stats.get('new_news', 0)} 条，已推送 {stats.get('pushed', 0)} 条消息。"
            )
        if not targets:
            msg += "\n⚠️ 还没有绑定任何会话：发送 /mcje_bind 绑定当前会话。"
        if stats.get("errors"):
            msg += "\n❌ 错误：" + "；".join(str(x) for x in stats["errors"][:3])
        yield event.plain_result(msg)

    @filter.command("mcje_test")
    async def mcje_test(self, event: AstrMessageEvent):
        """发送一条测试消息，确认推送能送达当前会话"""
        ok = await self._send_text(event.unified_msg_origin, "✅ MC Java 更新推送测试：消息可以送达本会话。")
        yield event.plain_result("测试消息已发送。" if ok else "❌ 测试消息发送失败，请查看 AstrBot 日志。")
