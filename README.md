# Hermes Search Priority

> 智能搜索路由 v3 - 集成 Agent Reach 引擎矩阵，全渠道并行搜索

A smart search routing skill for [Hermes Agent](https://hermes-agent.nousresearch.com/) that orchestrates **15+ search engines in parallel** for maximum coverage and real-time information retrieval.

## ✨ Features

- 🔥 **15 engines in parallel** - Traditional search engines + social platforms + video + code + semantic search
- 🚀 **390+ results per query** - Maximum coverage across Chinese and English sources
- 🇨🇳 **China-optimized** - Baidu, Volcengine, Bailian, Weibo, Xiaohongshu, Bilibili
- 🌐 **Global coverage** - Tavily, AnySearch, Exa, Twitter/X, YouTube, GitHub, V2EX
- 🤖 **Agent-native** - Volcengine Doubao MCP for Agent Plan subscribers
- 📱 **Social scraping** - Camofox browser automation for Twitter/Weibo/Xiaohongshu
- 🔍 **Semantic search** - Exa for meaning-based retrieval
- 📡 **RSS support** - Feed subscription monitoring
- ⚡ **Fast** - execute_code batch processing for non-Camofox engines
- 🛡️ **Resilient** - Failed engines don't block, results still delivered

## 📊 Engine Matrix

| Engine | Type | Max Results | Strength |
|--------|------|-------------|----------|
| Baidu | API Key | 50 | 🇨🇳 Chinese, encyclopedia, local |
| Volcengine | API Key | 50 | 📰 News, authority filter |
| Volcengine Doubao (MCP) | Agent Plan | 50 | 🔥 Agent-native, fastest (1.4s) |
| Bailian Web Search | DashScope CLI | 20 | 🇨🇳 Alibaba, encyclopedia |
| Tavily | API Key | 20 | 🇬🇧 English depth |
| AnySearch | Anonymous | 20 | 🌐 Global perspective |
| Twitter/X | Camofox | 30 | 🐦 Real-time, tech circle |
| Weibo | Camofox | 30 | 🇨🇳 Hot search, trending |
| Xiaohongshu | Camofox | 20 | 🇨🇳 Notes, lifestyle |
| YouTube | yt-dlp | 10 | 🎬 Video content |
| Bilibili | bili-cli | 20 | 🇨🇳 Chinese video |
| GitHub | gh CLI | 20 | 💻 Open source |
| V2EX | API | 10 | 💬 Tech community |
| Exa | MCP | 10 | 🔍 Semantic search |
| Jina Reader | curl | on-demand | 🌐 Web extraction |
| RSS | feedparser | on-demand | 📡 Feed monitoring |

## 🚀 Installation

```bash
# Clone into Hermes skills directory
cd ~/.hermes/skills/search/
git clone https://github.com/<your-username>/hermes-search-priority.git search-priority

# Or add as submodule
cd ~/.hermes/skills/search/
git submodule add https://github.com/<your-username>/hermes-search-priority.git search-priority
```

### Prerequisites

- Hermes Agent installed
- API keys for: Baidu, Volcengine, Tavily, AnySearch
- Optional: Volcengine Agent Plan (for Doubao MCP), Bailian API key
- Optional: Camofox browser server for Twitter/Weibo/Xiaohongshu scraping
- Optional: `gh` CLI, `yt-dlp`, `bili-cli` for respective engines

## 📁 Structure

```
hermes-search-priority/
├── SKILL.md                          # Main skill definition
├── README.md                         # This file
├── LICENSE                           # MIT
├── scripts/
│   ├── agent_reach_search.py         # Agent Reach unified script
│   ├── tvly_zh.py                    # Tavily Chinese enhancement wrapper
│   ├── weibo_camofox.py              # Weibo Camofox integration
│   └── xiaohongshu_camofox.py        # Xiaohongshu Camofox integration
└── references/
    ├── quick-reference.md            # Command syntax reference
    ├── camofox-platform-quirks.md    # Camofox platform pitfalls
    ├── parallel-batch-template.md    # Parallel batch template
    ├── volcengine-search-mcp-setup.md # Volcengine MCP setup
    ├── web-backend-config.md         # Hermes web backend config
    ├── agent-reach-setup.md          # Agent Reach setup
    ├── credential-pitfalls.md        # Credential pitfalls
    ├── secrets-management.md         # API key security guide
    └── in-place-file-edit-gotcha.md  # File editing gotchas
```

## 📖 Usage

In Hermes Agent, simply ask any question that needs web search. The skill auto-loads and orchestrates all engines:

```
User: 搜索今日AI新闻
Agent: [Loads search-priority skill]
       [Splits into subtopics: 国际/国内/科技/财经]
       [Launches 15 engines in parallel]
       [Deduplicates and categorizes results]
       [Outputs battle report with engine × count matrix]
```

### Multi-round Expansion

If results are insufficient, trigger three-axis expansion:
- **Time axis**: OneDay → OneWeek → OneMonth
- **Topic axis**: Single keyword → International/Tech/Society/Finance/Sports
- **Engine axis**: Add unused engines

## 🔧 Configuration

See `references/` for detailed setup guides for each engine.

## 📄 License

MIT - see [LICENSE](LICENSE)

## ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=<your-username>/hermes-search-priority&type=Date)](https://star-history.com/#<your-username>/hermes-search-priority&Date)
