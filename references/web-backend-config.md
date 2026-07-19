# Hermes Web Backend Configuration

## How It Works

Hermes routes `web_search` and `web_extract` tool calls through pluggable backends.

| Config Key | Controls | Fallback |
|------------|---------|----------|
| `web.search_backend` | `web_search` tool | `web.backend` |
| `web.extract_backend` | `web_extract` tool | `web.backend` |
| `web.backend` | Both (if specific keys unset) | auto-detect from env vars |

When none are set, Hermes auto-detects based on which API key/env var is present.

## Built-in Backends

| Backend | Search | Extract | Env Var | Free Tier |
|---------|:------:|:------:|---------|-----------|
| `ddgs` | ✅ | ❌ | none needed | **unlimited** |
| `google-cse` | ✅ | ✅ | `GOOGLE_CSE_ID` + `GOOGLE_CSE_API_KEY` | 100/day |
| `tavily` | ✅ | ✅ | `TAVILY_API_KEY` | 1000/month |
| `exa` | ✅ | ✅ | `EXA_API_KEY` | 1000/month |
| `brave-free` | ✅ | ❌ | none needed | 2000/month |
| `searxng` | ✅ | ❌ | self-hosted URL | unlimited |
| `firecrawl` | ✅ | ✅ | `FIRECRAWL_API_KEY` | paid |
| `xai` | ✅ | ✅ | `XAI_API_KEY` | varies |

## Optimal Config (this server)

```yaml
# ~/.hermes/config.yaml
web:
  search_backend: ddgs        # free, unlimited, no key
  extract_backend: tavily      # 1000/mo, quality full-page extract
```

**Rationale:** Split search and extract to different backends — DDGS costs nothing for search, Tavily quota only consumed when reading full pages.

## Available API Keys (this server)

- `TAVILY_API_KEY` — configured in `~/.hermes/.env`
- `EXA_API_KEY` — configured in `~/.hermes/.env`
- `GOOGLE_CSE_ID` — configured in `~/.hermes/.env`
- `ANYSEARCH_API_KEY` — configured in `~/.hermes/skills/anysearch/.env` (skill-level, not Hermes web backend)

## Backend vs Skill/MCP Search Layers

Hermes has **three independent search layers** — they don't share quotas:

1. **Hermes web tools** (`web_search` / `web_extract`) — governed by `web.*_backend` config
2. **MCP servers** (bailian-websearch, exa, mcp-fetch) — independent API calls
3. **Skills** (anysearch, baidu-search, byted-web-search, tavily-search, search-priority) — independent CLI/API calls

## Changing Backend

```bash
# Via hermes config set
hermes config set web.search_backend ddgs
hermes config set web.extract_backend tavily

# Or edit config.yaml directly (use Python, not patch tool)
python3 -c "
import yaml
with open('~/.hermes/config.yaml') as f:
    cfg = yaml.safe_load(f)
cfg['web']['search_backend'] = 'ddgs'
cfg['web']['extract_backend'] = 'tavily'
with open('~/.hermes/config.yaml', 'w') as f:
    yaml.safe_dump(cfg, f, default_flow_style=False, allow_unicode=True)
"
```

Requires Hermes restart to take effect.
