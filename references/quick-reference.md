# Search Engines Quick Reference v2

## 核心规则

- **全部并行**，不串行等结果
- **百度/火山 count=50**，Tavily/AnySearch max-results=20
- **Twitter 走 Camofox**（默认30条），需 camoufox-server 运行中
- **Google 已移除**，英文搜索走 AnySearch + Tavily

---

## 1. Twitter/X (Camofox 浏览器) — 一手消息、科技圈

```bash
# 通过 Camofox 渲染 x.com/home 时间线，抓取后本地关键词过滤
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py twitter "<关键词>" 30

# 全量时间线（不过滤）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py twitter "" 30
```

**机制**: Camofox 注入 Cookie → 渲染 x.com/home → 小步滚动 + `/content` 高频提取 → 关键词本地过滤
**限制**: 单次上限约 30-50 条（X.com 虚拟列表回收），默认 30 条
**前置**: `camoufox-server.service` 运行中 + Cookie 文件有效
**失败处理**: Camofox 未启动 → 跳过；Cookie 过期 → 跳过并提示

## 1b. 微博 Weibo (Camofox 浏览器) — 热搜榜、热门信息流、关键词搜索

```bash
# 热搜榜+热门信息流（不需要Cookie也能用，有Cookie可看到完整50条热搜）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo hot 30

# 微博搜索关键词（需要Cookie，s.weibo.com 要求登录）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo "search:AI智能体" 20

# 信息流带关键词过滤
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py weibo "AI" 10
```

**Cookie**: `/root/.agent-browser/weibo_state.json`（SUB/SCF/WBPSESS等10条）
**限制**: 与Twitter共用Camofox，串行使用（1.8G内存）

## 1c. 小红书 Xiaohongshu (Camofox 浏览器) — 笔记搜索、推荐页

```bash
# 搜索关键词（需要Cookie，需等~9秒+滚动触发加载）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py xiaohongshu "AI智能体" 20

# 推荐页（explore，不需Cookie也有内容但有限）
python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py xiaohongshu explore 20
```

**机制**: Camofox 注入 Cookie → 先访问explore激活session → 导航搜索页 → 滚动触发加载(等~9秒) → 提取.note-item
**Cookie**: `/root/.agent-browser/xiaohongshu_state.json`（web_session/a1/gid等16条）
**注意**: 搜索结果需滚动才能加载，骨架屏不滚不消失；与Twitter/微博串行共用Camofox

## 2. Baidu Search — 每次 50 条

```bash
# 基础搜索（不限制时间）
python3 ~/.hermes/skills/baidu-search/scripts/search.py \
  '{"query":"<关键词>","count":50}'

# 带时间过滤
python3 ~/.hermes/skills/baidu-search/scripts/search.py \
  '{"query":"<关键词>","count":50,"freshness":"pw"}'
```

**Params**:
| Param | Type | Values |
|-------|------|--------|
| `query` | str | (required) |
| `count` | int | **50** (上限) |
| `freshness` | str | `pd`(24h), `pw`(7d), `pm`(31d), `py`(365d), `YYYY-MM-DDtoYYYY-MM-DD` |

## 3. Volcano Engine (byted-web-search) - 每次 50 条

```bash
python3 ~/.hermes/skills/byted-web-search/scripts/web_search.py \
  "<关键词>" -c 50 --time-range OneWeek
```

**Options**:
| Flag | Values | Description |
|------|--------|-------------|
| `--count` / `-c` | **50** (上限) | Results count |
| `--type` / `-t` | `web`, `image` | Search type |
| `--time-range` | `OneDay`, `OneWeek`, `OneMonth`, `OneYear`, `YYYY-MM-DD..YYYY-MM-DD` | Time filter |
| `--auth-level` | `0` (all), `1` (authoritative only) | Source authority filter |
| `--query-rewrite` | flag | Enable query rewriting |

## 3b. 火山豆包搜索 MCP (volcengine-search) - 每次 50 条，参数全拉满

**AgentPlan 套餐自带 Harness 联网搜索，Agent 原生调用，响应最快(~1.4s)**

对话中直接调用（MCP 工具已加载）：
```
tool_call(mcp__volcengine_search__web_search, {
  "Query": "<关键词>",          # 1~100 字符
  "Count": 50,                  # 最大值 web=50, image=5
  "SearchType": "web",          # web 或 image
  "TimeRange": "",              # 空=不限时间(最全) / OneDay / OneWeek / OneMonth / OneYear
  "AuthLevel": 0                # 0=全部(覆盖最广) 1=仅权威源
})
```

**最大覆盖配置**：Count=50 + TimeRange="" + AuthLevel=0 + SearchType=web
**权威源模式**：AuthLevel=1（仅 gov/edu/官媒）
**额度**：Small 50次/月 | Medium 150次/月 | Large 400次/月 | Max 800次/月
**特点**：与 byted-web-search 独立计费，互不抢额度；结果含 Summary/Content/Url/PublishTime/AuthInfoDes

## 3c. 百炼联网搜索 (bailian search web) - 每次 20 条，阿里百炼 DashScope

**通过百炼 CLI 直接调用，走 DashScope API，无需 MCP 协议**

```bash
# 基础搜索
bailian search web --query "<关键词>" --count 20

# JSON 输出
bailian search web --query "<关键词>" --count 20 --output json
```

**Options**:
| Flag | Values | Description |
|------|--------|-------------|
| `--query` | str (必填) | 搜索关键词 |
| `--count` | **20** (上限) | 传 50/100 也只返回 20 条 |
| `--output` | `text`, `json` | 输出格式 |
| `--api-key` | `sk-xxx` | 百炼通用 API Key |

**认证**：API Key 模式（`bailian auth login --api-key sk-xxx`），不需要 Console 认证
**额度**：按量付费，有免费额度（`bailian usage free` 查询）
**特点**：中文覆盖强（百科/百家号）；snippet 较长质量高；JSON 输出嵌套结构（content[0].text 内含 pages 数组）
**集成**：独立 CLI，可直接加入 execute_code subprocess 并行批次，timeout=30s

## 4. Tavily - 每次 20 条，深度优先

```bash
# 中文搜索推荐用增强包装（自动补英文同义词）
python3 ~/.hermes/skills/search/search-priority/scripts/tvly_zh.py "<query>" 20 advanced

# 纯英文直接用 tvly
tvly search "<English query>" --max-results 20 --depth advanced --json
```

**Depths**: `ultra-fast` | `fast` | `basic` | `advanced`（推荐）

## 5. Google — 已移除

Google Custom Search API 已移除，服务器 IP 被 Google 标记为机器人。
英文搜索走 AnySearch（主）+ Tavily（深度兜底）。

## 6. AnySearch — 每次 20 条

```bash
python3 ~/.hermes/skills/anysearch/scripts/anysearch_cli.py search \
  "<query>" --max_results 20
```

**优势**: 匿名无限制、全球视角、独家发现率高（Al Jazeera/BBC 等国际源）
**定位**: Google 被墙时的英文搜索主力 + 兜底引擎

---

## 并行矩阵模板

### 新闻搜索（5 主题 × 4 引擎）

```bash
# 同时发起以下所有搜索（一个 terminal 调用块）

# 国际要闻
python3 byted-web-search/scripts/web_search.py "international news today" -c 50 --time-range OneWeek &
python3 anysearch/scripts/anysearch_cli.py search "world news breaking today" --max_results 20 &
tvly search "top world news today" --max-results 20 --search-depth advanced --json &

# 国内新闻
python3 baidu-search/scripts/search.py '{"query":"国内新闻","count":50,"freshness":"pw"}' &
python3 byted-web-search/scripts/web_search.py "国内新闻 社会热点" -c 50 --time-range OneWeek &
python3 search-priority/scripts/agent_reach_search.py weibo hot 30 &

# 科技/AI
python3 byted-web-search/scripts/web_search.py "科技 AI 新闻" -c 50 --time-range OneWeek &
python3 anysearch/scripts/anysearch_cli.py search "AI technology news 2026" --max_results 20 &
python3 search-priority/scripts/agent_reach_search.py weibo "search:AI智能体" 20 &

# 财经
python3 baidu-search/scripts/search.py '{"query":"财经新闻","count":50,"freshness":"pw"}' &
python3 anysearch/scripts/anysearch_cli.py search "financial markets news" --max_results 20 &

# 体育
python3 baidu-search/scripts/search.py '{"query":"体育新闻","count":50,"freshness":"pw"}' &

wait
```

## 失败处理速查

| 引擎 | 典型错误 | 动作 |
|------|---------|------|
| Twitter | Camofox 未启动 / Cookie 过期 | 跳过，提示启动 camoufox-server |
| 微博 | Camofox 未启动 | 跳过；热搜/信息流不需Cookie仍可用 |
| 微博 | 搜索需登录Cookie过期 | 热搜/信息流继续用，搜索跳过 |
| Google | sorry 页面 / CAPTCHA | 跳过，走 AnySearch |
| 百度 | 超时/空返回 | 重试 1 次 |
| 火山 | 超时 | 重试 1 次 |
| Tavily | 超时 | 跳过，AnySearch 兜底 |
| AnySearch | 超时 | 重试 2 次（唯一兜底） |
