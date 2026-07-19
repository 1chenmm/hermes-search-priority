---
name: search-priority
description: 智能搜索路由 v3 — 集成 Agent Reach 引擎矩阵，全渠道并行搜索
version: 3.1.0
---

# 智能搜索路由 v3 (Search Priority)

> GitHub: https://github.com/<your-username>/hermes-search-priority
> 公共版本已去敏，含完整 README 和安装说明。

## ⚠️ 强制加载规则（MANDATORY）

**收到任何搜索请求时，必须先 `skill_view(name='search-priority')` 加载本技能，再执行搜索。无例外。**

常见错误：图省事直接调用 `web_search` 或 `execute_code` 搜了一轮，被用户提醒"你没用搜索技能"。即使查询看起来很简单（如"火山引擎 AgentPlan 是什么"），也必须先加载本技能走全并行矩阵。用户对此非常敏感，漏一次就是一次信任损失。memory 里写了"每次搜索必须先加载search-priority技能"是用户原话强化，不是建议。

## 核心原则

```
🔥 全引擎并行 — 不再串行等待、不再提前截停
🔥 每引擎 ≥50 条(API) 或 ≥10 条(CLI) — 数量保障覆盖
🔥 Twitter 走 Camofox 时间线 - Cookie 有效时直接抓取+关键词过滤
🔥 主题拆分 — 单查询拆多路，每路独立搜
🔥 多轮扩展 — 用户说"不够"→ 时间轴/主题轴/引擎轴三轴扩展
🔥 失败即跳过 — 引擎挂了不阻塞，结果照出
```

## 引擎矩阵 v3（集成 Agent Reach）

```
引擎              方式            配额          强项                       可靠性
──────────────────────────────────────────────────────────────────────────────
百度               API Key        1500次/月     🇨🇳 中文、百科、本地         ★★★★★
火山引擎           API Key        500次/月      📰 新闻时效、权威源过滤     ★★★★★
火山豆包搜索(MCP)  AgentPlan Key  50-800次/月   🔥 官方联网搜索、Agent原生   ★★★★★
百炼联网搜索(CLI)  DashScope Key  按量付费       🇨🇳 阿里百炼、百科权威        ★★★★★
Tavily             API Key        不限速         🇬🇧 英文深度、多源          ★★★★
AnySearch          匿名           无限制         🌐 全球视角、垂直领域       ★★★★
Twitter/X (AR)  Camofox 🆕    Cookie         🐦 时间线+关键词过滤           ★★★☆
微博 (AR)         Camofox 🆕     无需Cookie     🇨🇳 热搜榜、热门信息流        ★★★★
小红书 (AR)       Camofox 🆕     Cookie        🇨🇳 笔记搜索、推荐页         ★★★★
YouTube (AR)      yt-dlp 🆕      无限制         🎬 视频内容搜索             ★★★★★
Bilibili (AR)     bili-cli 🆕    无限制         🇨🇳 中文视频、字幕           ★★★★
GitHub (AR)       gh CLI 🆕      无限制         💻 开源代码、项目            ★★★★
V2EX (AR)         API 🆕         无限制         💬 技术社区、热点            ★★★★
Jina Reader (AR)  curl 🆕        无限制         🌐 任意网页内容提取          ★★★★★
Exa (AR)          mcporter 🆕    免费           🔍 语义搜索                 ★★★★
RSS (AR)          feedparser     无限制         📡 订阅源                   ★★★★★
```

> 🆕 = 通过 Agent Reach 新增的引擎渠道
Twitter/X 走 Camofox 浏览器方案：注入 Cookie -> 渲染 x.com/home -> 小步滚动提取推文 -> 本地关键词过滤。单次上限约 30-50 条（X.com 虚拟列表回收），默认 30 条
> Google Custom Search 已移除 - 配置链路过长且项目限制多，AnySearch 已覆盖其作用
> X.com GraphQL 搜索 API 已移除（2026-07-19）- Cookie 认证频繁失效（HTTP 401/code 32），维护成本高，Camofox 浏览器方案更稳定

## 执行模式：全并行矩阵

### 第一步：主题拆分

收到搜索请求后，将单一查询拆分为 3-5 个**独立子主题**，例如：

```
"搜索今日新闻"
  →
  ├─ 子主题1: 国际要闻 (中英文双搜)
  ├─ 子主题2: 国内/社会
  ├─ 子主题3: 科技/AI
  ├─ 子主题4: 财经
  └─ 子主题5: 体育/娱乐 (如果是世界杯期间等)
```

每个子主题分配至少 2 个引擎（一中一英），全部并行执行。

### 第二步：并行矩阵执行

**⚠️ 必须使用全部 14 个引擎**（除非用户明确说"只用某几个"或某个引擎明显不适用如搜中国本地信息跳过Twitter）。

**常见错误**：只调用 4-5 个引擎就汇报结果。用户期望看到全部引擎的覆盖，即使某些引擎返回 0 条也要报告。

**一次性发起所有搜索**，不做串行等结果再判断是否继续。每引擎每子主题独立搜。

```
子主题 × 全部引擎 = 并行任务矩阵（14 引擎）

必须调用的引擎清单：
1. 百度 (baidu-search)
2. 火山引擎 (byted-web-search)
3. 火山豆包搜索 MCP (volcengine-search) - 如已配置
4. 百炼联网搜索 (bailian search web) - 阿里百炼 DashScope
5. Tavily (tvly CLI 或 tvly_zh.py)
6. AnySearch (anysearch_cli.py)
7. Twitter/X (Camofox 浏览器时间线，默认30条，支持关键词过滤)
8. 微博 (agent_reach_search.py weibo)
9. 小红书 (agent_reach_search.py xiaohongshu)
10. YouTube (agent_reach_search.py youtube)
11. GitHub (agent_reach_search.py github)
12. V2EX (agent_reach_search.py v2ex)
13. Bilibili (agent_reach_search.py bilibili)
14. Jina Reader (agent_reach_search.py web，按需读取搜索结果URL)
15. Exa (agent_reach_search.py exa)
16. RSS (agent_reach_search.py rss，如有订阅源)
```
5. Twitter/X (Camofox 浏览器时间线，默认30条，支持关键词过滤)
6. 微博 (agent_reach_search.py weibo)
7. 小红书 (agent_reach_search.py xiaohongshu)
8. YouTube (agent_reach_search.py youtube)
9. GitHub (agent_reach_search.py github)
10. V2EX (agent_reach_search.py v2ex)
11. Bilibili (agent_reach_search.py bilibili)
12. Jina Reader (agent_reach_search.py web，按需读取搜索结果URL)
13. Exa (agent_reach_search.py exa)
14. RSS (agent_reach_search.py rss，如有订阅源)
```

**调用示例**（科技AI子主题，并行执行全部引擎）：
```bash
# 百度+火山+Twitter+微博+YouTube+GitHub+V2EX+B站+Exa — 全部并行
python3 ~/.hermes/skills/baidu-search/scripts/search.py '{"query":"AI新闻","count":50}'
python3 ~/.hermes/skills/byted-web-search/scripts/web_search.py "AI新闻" -c 50 --time-range OneWeek
tvly search "AI news" --max-results 20 --depth advanced
python3 ~/.hermes/skills/anysearch/scripts/anysearch_cli.py search "AI news" --max_results 20
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo "AI" 30
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py youtube "AI" 10
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py github "AI" 20
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py v2ex
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py bilibili "AI" 20
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py exa "AI news" 10
# Twitter Camofox 时间线 (需Cookie有效)
# 小红书 (需Cookie，串行调用，等9秒+滚动)
# Jina Reader: 对前几个引擎返回的URL做深度读取
# RSS: 如有订阅源则读取
```

### 第三步：去重整合

所有结果收回后：
1. 按 URL 去重（同一链接多引擎命中 -> 保留最详细版本）
2. 按类别分组
3. 标注每条来源引擎
4. 输出战报（各引擎成功/失败 + 条数 + 独有发现）

### 推荐执行方式：execute_code 批处理（非 Camofox 引擎）

在 `execute_code` 中用 `subprocess.run` 把所有**非 Camofox 引擎**一次性并行跑完，比逐个 terminal 调用快得多。模板见 `references/parallel-batch-template.md`。要点：
- Camofox channel（Twitter/微博/小红书）**不能**放进同一个 subprocess 批次并行跑（串行冲突），单独串行调用
- `agent_reach_search.py` 只认 10 个 channel，AnySearch/Tavily/百度/火山是独立 CLI，不要混传
- 每个引擎 `timeout=60` 足够，输出截断到 3000 字符避免回灌过大
- 返回结果按引擎分组打印，方便后续去重整合

---

## Agent Reach 引擎命令（统一脚本）

Agent Reach 渠道通过统一脚本调用：

```bash
# Twitter/X 时间线（通过 Camofox 浏览器渲染，默认30条，支持关键词过滤）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py twitter "Kimi K3" 30

# Twitter/X 全量时间线（不过滤关键词）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py twitter "" 30

# 微博热搜榜+热门信息流（无需Cookie）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo hot 30

# 微博信息流带关键词过滤
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo "AI" 10

# 微博搜索关键词（需要Cookie，s.weibo.com 要求登录）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo "search:AI" 30

# 小红书搜索关键词（需要Cookie，等~9秒+滚动触发加载）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py xiaohongshu "AI智能体" 20

# 小红书推荐页（explore，不需Cookie也有限内容）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py xiaohongshu explore 20

# YouTube 视频搜索
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py youtube "<关键词>" 10

# Bilibili 搜索
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py bilibili "<关键词>" 20

# GitHub 仓库搜索
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py github "<关键词>" 20

# V2EX 热门话题
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py v2ex

# 网页读取（Jina Reader）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py web "<URL>"

# Exa 语义搜索
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py exa "<关键词>" 10

# RSS 订阅源读取
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py rss "<feed_url>" 10
```

## 原有引擎命令

### 百度搜索（每次请求 ≥50 条）

```bash
python3 ~/.hermes/skills/baidu-search/scripts/search.py \
  '{"query":"<关键词>","count":50}'
python3 ~/.hermes/skills/baidu-search/scripts/search.py \
  '{"query":"<关键词>","count":50,"freshness":"pw"}'
```

时间参数: `pd`(24h) / `pw`(7d) / `pm`(31d) / `py`(365d)

### 火山引擎搜索（每次请求 50 条）

```bash
python3 ~/.hermes/skills/byted-web-search/scripts/web_search.py \
  "<关键词>" -c 50 --time-range OneWeek
```

时间参数: `OneDay` / `OneWeek` / `OneMonth` / `OneYear`
权威过滤: `--auth-level 1` 仅权威源 (gov/edu/官媒)

### 火山豆包搜索 MCP（每次请求 50 条，参数全拉满）

**AgentPlan 套餐自带的 Harness 联网搜索，通过 MCP 接入，Agent 原生调用。**

对话中直接调用（重启 gateway 后工具已加载）：
```
tool_call(mcp__volcengine_search__web_search, {
  "Query": "<关键词 1~100字符>",
  "Count": 50,              # 最大值 web=50, image=5
  "SearchType": "web",      # web 或 image
  "TimeRange": "OneYear",   # OneDay/OneWeek/OneMonth/OneYear（默认空=不限时间=最全）
  "AuthLevel": 0            # 0=全部(默认,结果最多) 1=仅权威源(gov/edu/官媒)
})
```

**最大覆盖配置**（搜索能力最大化）：
- `Count=50`：返回条数拉满（web 上限 50）
- `TimeRange=""`：留空=不限时间，返回最全结果；如需时效性用 `OneMonth`
- `AuthLevel=0`：返回所有权威等级结果（含正常权威+非常权威），覆盖最广
- `SearchType=web`：网页搜索；图片搜索用 `image`（上限5条）

**权威源模式**（需要 gov/edu/官媒时）：
- `AuthLevel=1`：仅返回非常权威源，过滤掉博客/论坛/CSDN等

**额度**（AgentPlan 套餐赠送，按月刷新）：
- Small: 50次/月 | Medium: 150次/月 | Large: 400次/月 | Max: 800次/月
- 与火山引擎 byted-web-search 独立计费，互不抢额度

**调用优先级**：对话中首选 MCP 工具（最快，1.4秒响应）；execute_code 批处理时作为第3引擎加入并行矩阵

**并行矩阵集成**：在 execute_code 批处理中，火山豆包搜索 MCP 不能用 subprocess 直接调（需要 MCP 协议握手），应通过 `tool_call` 在对话层调用，或单独用 JSON-RPC subprocess 方式（见 references/volcengine-search-mcp-setup.md）。非 Camofox 引擎并行批次照常跑，火山豆包搜索在对话层补充调用

### 百炼联网搜索（每次请求 20 条，阿里百炼 DashScope）

**通过百炼 CLI 直接调用，无需 MCP 协议，走 DashScope API。**

```bash
# 基础搜索（默认 text 输出，含 snippet/title/url/hostname/hostlogo）
bailian search web --query "<关键词>" --count 20

# JSON 输出（结构: content[0].text 里嵌套 JSON，含 pages 数组）
bailian search web --query "<关键词>" --count 20 --output json

# 指定 API Key（不读配置时）
bailian search web --query "<关键词>" --count 20 --api-key sk-xxx
```

**参数**:
| 参数 | 类型 | 值 | 说明 |
|------|------|-----|------|
| `--query` | str | (必填) | 搜索关键词 |
| `--count` | int | **20** (上限) | 传 50/100 也只返回 20 条 |
| `--output` | str | `text` / `json` | 输出格式 |
| `--api-key` | str | `sk-xxx` | 百炼通用 API Key（非 Coding Plan 专属 Key） |

**最大覆盖配置**：`--count 20`（上限就是20，无法更多）
**认证**：API Key 模式即可（`bailian auth login --api-key sk-xxx`），不需要 Console 认证
**额度**：按量付费，有免费额度（`bailian usage free` 查询）
**特点**：中文覆盖强，百科/百家号内容多；结果含 snippet 较长，质量高；走 DashScope API 绕过 MCP 协议，连接稳定

**JSON 输出解析**（嵌套结构）：
```python
import json
d = json.loads(raw_output)
inner = json.loads(d["content"][0]["text"])  # 嵌套 JSON
pages = inner["pages"]  # [{"snippet","hostname","hostlogo","title","url"}, ...]
```

**并行矩阵集成**：`bailian search web` 是独立 CLI，可直接加入 execute_code 的 subprocess 并行批次（与百度/火山/AnySearch/Tavily 同级），timeout=30s 足够

### Tavily 搜索（每次请求 20 条，深度优先）

```bash
# 中文 query 用增强包装（自动补英文同义词，命中率更高）
python3 ~/.hermes/skills/search/search-priority/scripts/tvly_zh.py "<中文或英文 query>" 20 advanced

# 纯英文直接用 tvly 即可
tvly search "<English query>" --max-results 20 --depth advanced --json
```

### AnySearch 搜索（每次请求 20 条，匿名无限制）

```bash
python3 ~/.hermes/skills/anysearch/scripts/anysearch_cli.py search \
  "<query>" --max_results 20
```

> AnySearch 已配 API Key (`as_sk_` 开头，存 `~/.hermes/skills/anysearch/.env`)，认证通道限速更高。
> Google Custom Search API 因项目限制和配置复杂已移除，AnySearch 完全覆盖其作用。
>
> **Hermes web 工具后端配置**：`web.search_backend` / `web.extract_backend` 控制 `web_search` / `web_extract` 工具的后端。最优配法：搜索走 `ddgs`（免费无限），读全文走 `tavily`（1000次/月）。三层搜索渠道（Hermes web 工具 / MCP / 技能）互不抢额度。详见 `references/web-backend-config.md`。

---

## 搜索引擎实际表现（基于 Agent Reach 集成后实测）

### 各引擎价值评估

| 引擎 | 综合评分 | 中文覆盖 | 英文覆盖 | 时效性 | 独家发现 | 稳定性 |
|------|---------|---------|---------|--------|---------|--------|
| 火山引擎 | ⭐⭐⭐⭐⭐ | ★★★★ | ★★★ | ★★★★★ | 中 | ★★★★★ |
| AnySearch | ⭐⭐⭐⭐ | ★★ | ★★★★★ | ★★★★ | **高** | ★★★★★ |
| 百度 | ⭐⭐⭐⭐ | ★★★★★ | ★ | ★★★ | 低 | ★★★★★ |
| **Twitter/AR** | ⭐⭐⭐⭐ | ★★★ | ★★★★ | ★★★★★ | **高** | ★★★★ |
| **YouTube/AR** | ⭐⭐⭐⭐ | ★★★ | ★★★★ | ★★★★ | 中 | ★★★★★ |
| **GitHub/AR** | ⭐⭐⭐ | ★★ | ★★★★★ | ★★★ | 高(代码) | ★★★★★ |
| **V2EX/AR** | ⭐⭐⭐ | ★★★★ | ★ | ★★★★ | 中 | ★★★★★ |
| **RSS/AR** | ⭐⭐⭐ | ★★★ | ★★★★ | ★★★★ | 中 | ★★★★★ |
| Tavily | ⭐⭐⭐ | ★ | ★★★★ | ★★★★ | 中 | ★★★★ |
| **B站/AR** | ⭐⭐⭐ | ★★★★★ | ★ | ★★ | 中 | ★★★★ |
| **Jina/AR** | ⭐⭐⭐ | ★★★ | ★★★★ | ★★★ | 中 | ★★★★★ |
| **Exa/AR** | ⭐⭐⭐ | ★★ | ★★★★ | ★★★ | 中 | ★★★★ |

### 实战数据（搜索"今日科技新闻"，12引擎并行）

```
火山引擎 ████████████████████ 35条  最全面
AnySearch ██████████████ 20条      独家最多
Twitter/AR ████████████████████████ 27条        一手消息、科技圈热议
YouTube/AR ████████████ 10条       视频内容
GitHub/AR  ████████████████████ 20条           热门开源项目
V2EX/AR    ████████████████████ 10条           技术社区讨论
百度       ██████████ 10条         国内视角
B站/AR     ████████████████████ 20条            中文视频
Tavily     ██████ 10条             英文精选
Exa/AR     ████████████████████ 10条            语义搜索
Jina/AR    —                       按需调用
```

**关键发现**：
- Agent Reach 新增的 Twitter/YouTube/GitHub/V2EX 几大渠道覆盖了原来漏掉的科技圈一手信息
- 若只用百度+火山 → 漏掉大量英文技术讨论和开源动态
- Twitter 时间线内容比搜索引擎更新更快，是独家新闻的主要来源
- Agent Reach 各渠道的"零API费用"降低了搜索成本

---

## Agent Reach 前置条件

Agent Reach 已安装并配置，各渠道状态：

```
✅ Twitter — Camofox 浏览器方案，Cookie 文件 /root/.agent-browser/twitter_state.json
✅ 微博 — Camofox 浏览器方案，热搜/信息流无需Cookie，搜索需Cookie(可选 /root/.agent-browser/weibo_state.json)
✅ 小红书 — Camofox 浏览器方案，搜索需Cookie(/root/.agent-browser/xiaohongshu_state.json)，推荐页不需Cookie
✅ YouTube — yt-dlp 已安装
✅ Bilibili — bili-cli 已安装
✅ GitHub — gh CLI 已安装
✅ V2EX — 直接 API 调用
✅ Jina Reader — 免费读取任意网页
✅ Exa — 语义搜索（免费）
```

### 故障排查

如果某个 Agent Reach 渠道失败：

```bash
# 查看 agent-reach 整体状态
source ~/.agent-reach-venv/bin/activate && agent-reach doctor

# 单独测试某个渠道
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py <channel> "<test query>"
```

## ⚠️ 常见坑（已踩，别再犯）

- **`agent_reach_search.py` 只认 10 个 channel**：`twitter`、`youtube`、`bilibili`、`github`、`v2ex`、`web`、`exa`、`rss`、`weibo`、`xiaohongshu`。**`anysearch` 和 `tavily` 不是 channel** —— 传进去会报 `{"ok": false, "error": "Unknown channel: anysearch"}` / `Unknown channel: tavily`。
  - AnySearch 是独立 CLI：`python3 ~/.hermes/skills/anysearch/scripts/anysearch_cli.py search "<query>" --max_results 20`
  - Tavily 是独立二进制：`tvly search "<query>" --max-results 20 --depth advanced --json`
  - 中文主力 baidu-search / byted-web-search 也是独立 CLI，不走 agent_reach。
  - 矩阵表里的引擎名 ≠ agent_reach 的 channel 名，混用必错。
  - 本 skill 是**默认搜索路由**，用户没指定别的引擎时直接用全并行矩阵；中文优先 baidu + byted，英文/独家发现用 anysearch + tavily 独立调用。
  - **百度 API Key 在 .env 但 subprocess 读不到（2026-07-19 踩坑）**：`BAIDU_API_KEY` 配在 `~/.hermes/.env` 里，但 `execute_code` 的 `subprocess.run` 不自动加载 `.env` 文件，导致百度报"未设置 API Key"。**解决**：在 execute_code 批处理开头手动加载 `.env` 到 env dict：`with open('~/.hermes/.env') as f: for line in f: ... env[k]=v`，再把 env 传给 subprocess。terminal 工具不受影响（shell 会 source .env）。
  - **端点漂移（2026-07 实测踩坑）**：`v2ex` 渠道原 `https://www.v2ex.com/api/v2/topics/hot` 已返回 404（v2 需 OAuth）。脚本已切到 v1 公开 JSON `https://www.v2ex.com/api/topics/hot.json`（无需鉴权，UA 带 Mozilla）。若未来该 v1 也 404，说明 v2ex 彻底弃用匿名 API，应弃用该渠道而非改回 v2。
  - **Exa 缺 key 不要瞎报 `exa failed`**：Exa 前置 ① mcporter 配了 exa server ② 环境变量 `EXA_API_KEY` 已设置。`.env` 里 `EXA_API_KEY` 默认是注释空值 → 脚本应在函数内 `os.environ.get("EXA_API_KEY")` 判空，缺则优雅返回"未配置 EXA_API_KEY"提示，而非无意义 `exa failed`。改完 `agent_reach_search.py` **必须实跑 8 个 channel 各一次**确认没改坏（v2ex/github/twitter 等对照未动引擎要复检）。
  - **数据截断导致条数偏少（2026-07-17 修复）**：`agent_reach_search.py` 各渠道原来统一截断 `data[:5000]`，导致 GitHub/V2EX/Exa 实际有数据但被砍到 2-3 条。已按渠道数据量分别调整：GitHub/B站/Jina/RSS/抖音 → 20K，Exa → 50K，V2EX → 65K（V2EX 热门帖 10 条就有 61KB）。**修改截断限制后必须实测各渠道实际返回条数**。
  - **B站默认搜用户不搜视频（2026-07-17 修复）**：`bili search "关键词"` 默认 `--type user`，只返回3条用户。必须加 `--type video -n 20` 才能搜到视频内容。
  - **Camofox `/health` 端点不存在**：健康检查用 `/tabs` 端点（返回列表或 405/404 都说明服务活着），不要用 `/health`。
  - **Twitter 健康检查不能用 `/health`**：`agent_reach_search.py` 中 `search_twitter()` 检查 Camofox 服务时用 `urllib.request.urlopen("/tabs")`，捕获 `HTTPError`（404/405 也说明服务活着），只有连接拒绝才报服务未启动。
  - **Camofox 串行冲突（2026-07-17 踩坑）**：在 `execute_code` 中用 `subprocess.run` 并行调用多个 Camofox channel（如 Twitter+微博+小红书同时跑）时，后启动的 channel 因为 Tab 被前一个占用而返回 0 条或假 FAIL。这些引擎本身没问题——单独重跑就正常。**Camofox channel 必须串行调用**：一个跑完关 Tab 再开下一个。非 Camofox channel（百度/火山/AnySearch/Tavily/GitHub/V2EX/B站等）可以安全并行。详见 `references/camofox-platform-quirks.md`。
  - **X.com GraphQL 搜索 API 已移除（2026-07-19）**：原方案通过 `x.com/i/api/graphql/{queryId}/SearchTimeline` 直调，但 Cookie 认证频繁失效（HTTP 401/code 32），queryId 也会随 X 前端更新漂移，维护成本高。已移除该方案，Twitter 搜索统一走 Camofox 浏览器时间线方案（`agent_reach_search.py twitter "<关键词>" 30`），实测稳定可用。
- **火山豆包搜索 MCP（2026-07-19 已验证可行）**：AgentPlan 套餐自带联网搜索 Harness，通过 MCP 接入。**关键陷阱**：官方文档的 uvx 子目录路径 `server/askecho_search_infinity` 是**错的**，实际正确路径是 `server/mcp_server_askecho_search_infinity`（带 `mcp_` 前缀）。用错路径报 `has no subdirectory`。MCP 工具加载后需要重启 gateway 才能在对话中直接调用 `mcp__volcengine-search__web_search`；重启前可手动通过 subprocess + JSON-RPC 调用。API Key 就是 AgentPlan 的 `ark-` Key 本身，不需要另外申请。详见 `references/volcengine-search-mcp-setup.md`。

## 多轮扩展机制

### 触发条件

| 条件 | 说明 |
|------|------|
| 用户说"不够""还有吗""更广一点" | 明确信号 |
| 某类别结果 < 5 条 | 该类别覆盖不足 |
| 某类别结果单一化 | 如全体育、无科技/社会 |
| 用户追加约束 | "近7天""国际的也要""科技方面" |

### 三轴扩展

```
时间轴: OneDay → OneWeek → OneMonth
主题轴: 单关键词 → 拆分为 国际/科技/社会/财经/体育 多路
引擎轴: 已用引擎 → 追加未用引擎 (如 火山→Tavily→Twitter→YouTube→GitHub)
```

### 扩展执行

第二轮仍然是**全并行矩阵**，不是串行补充：

```
第一轮:                              第二轮（并行矩阵扩展）:
"今日新闻"                           
  ├─ 百度(今天) ─→ 全是体育          ├─ 火山(国际,OneWeek,50条)
  ├─ 火山(今天) ─→ 只有3条           ├─ 火山(科技,OneWeek,50条)  
  └─ Twitter ❌                       ├─ 百度(综合,pw,50条)
                                      ├─ Twitter(时间线,20条)
                                      ├─ YouTube(科技,20条)
                                      ├─ GitHub(开源新闻,20条)
                                      ├─ V2EX(热门,10条)
                                      ├─ AnySearch(国际,20条)
                                      └─ AnySearch(AI科技,20条)
```

---

## 引擎失败处理

| 失败模式 | 症状 | 处理 |
|---------|------|------|
| Twitter Camofox 超时 | navigate networkidle 超时 | 正常现象，超时后页面已渲染，继续提取即可 |
| Twitter 时间线抓到0条 | Cookie 过期或服务未启动 | 检查 camoufox-server 状态 + Cookie 有效性，明确报告过期 |
| 微博 Camofox 超时 | navigate 超时 | 同Twitter，超时后页面已渲染，继续提取 |
| 微博 热搜0条 | 页面未完全渲染或选择器变化 | 增加 sleep 时间；检查 DOM 结构是否变更 |
| 微博 搜索需登录 | s.weibo.com 跳转登录页 | 检查 weibo_state.json Cookie 是否过期 |
| 小红书 搜索0条 | 搜索页骨架屏不消失 | 必须先访问explore激活session，再导航搜索页，等≥9秒+滚动触发加载 |
| 小红书 Cookie过期 | 搜索页空白或跳登录 | 检查 xiaohongshu_state.json 中 web_session 是否有效 |
| 抖音 搜索弹验证码 | "验证码中间页" + 滑块拼图 | Cookie有效但Camofox指纹被检测，暂不可用。建议用百度/火山间接搜抖音内容 |
| Camofox 串行冲突 | 多个Camofox channel并行调用时部分返回0条或假FAIL | Twitter/微博/小红书共用9377端口，必须串行调用，不能在execute_code里并行跑多个Camofox channel |
| 百度/火山 API 超时 | 超时或空返回 | 重试 1 次，仍失败则跳过 |
| Tavily 超时 | 超时 | 跳过，AnySearch 英文兜底 |
| AnySearch 超时 | 超时 | 唯一兜底引擎，重试 2 次 |

---

## 搜索中国本地人物/机构

搜索国内学校、教师、政府人员等时：

1. **Twitter 搜不到中国本地信息** — 直接跳过
2. **百度搜"学校名+人名"最有效**，如 `XX中学 张三`
3. **政府官网最权威** — 优先看 `.gov.cn` 域名
4. **用户纠正人名时优先信用户** — 百度百科可能过时，同音字易错

---

## 执行清单 (Checklist)

每次搜索请求时：

- [ ] 拆分查询为 3-5 个子主题
- [ ] 为每个子主题分配 2+ 引擎（一中一英）
- [ ] 优先使用 Agent Reach 渠道（Twitter/微博/小红书/YouTube/GitHub/V2EX/B站/Jina）
- [ ] Twitter 走 Camofox 浏览器时间线（默认30条，支持关键词过滤，Cookie 有效时直接用）
- [ ] 微博用 Camofox 抓取热搜榜+信息流（默认30条），搜索用 `search:` 前缀
- [ ] 小红书用 Camofox 搜索笔记（需Cookie，等~9秒+滚动触发），默认20条
- [ ] Camofox 共用：Twitter/微博/小红书串行调用（1.8G内存，不开多个Tab）
- [ ] 火山引擎用 `-c 50`，百度用 `count:50`，百炼用 `--count 20`（上限）
- [ ] AnySearch 作为英文主力，无需兜底
- [ ] 去重整合后输出战报（引擎×条数+独有发现）
- [ ] 若用户反馈"不够"→ 触发多轮扩展
- [ ] Agent Reach 渠道失败时检查 `agent-reach doctor`

## 支持文件

- `references/quick-reference.md` — 各引擎完整命令语法与参数表
- `references/camofox-platform-quirks.md` - Camofox四平台接入陷阱：微博热搜双DOM结构、小红书骨架屏滚动触发、X搜索页报错、抖音验证码、串行调用规则
- `references/secrets-management.md` — API Key 安全写入指南
- `references/agent-reach-setup.md` — Agent Reach 安装/认证陷阱/渠道状态/故障排查
- `scripts/agent_reach_search.py` — Agent Reach 渠道统一调用脚本
- `scripts/tvly_zh.py` — Tavily 中文增强包装（中文 query 自动补英文同义词，命中率更高）
- `references/in-place-file-edit-gotcha.md` - 本环境就地改文件的可靠写法（execute_code 的 write_file 不落盘，用 terminal heredoc）
- `references/web-backend-config.md` - Hermes web 工具后端系统（search_backend/extract_backend 配置、内置后端对比、最优配法）
- `references/parallel-batch-template.md` - execute_code + subprocess.run 批量并行调用非 Camofox 引擎的模板代码（2026-07-19 验证）
- `references/volcengine-search-mcp-setup.md` - 火山豆包搜索 MCP 接入指南：config.yaml 配置、子目录路径陷阱、手动调用方法、额度说明（2026-07-19 验证）
