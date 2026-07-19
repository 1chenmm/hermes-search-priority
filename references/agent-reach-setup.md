# Agent Reach 集成笔记

## 已安装版本
- agent-reach v1.5.0 (`~/.agent-reach-venv/`)
- twitter-cli v0.8.5 (pipx)
- bili-cli v0.6.2 (pipx)
- rdt-cli v0.4.2 (pipx)
- ffmpeg (static binary at `/usr/local/bin/ffmpeg`)

## 渠道状态

| 渠道 | 工具 | 状态 |
|------|------|------|
| Twitter/X | twitter-cli | ✅ Cookie有效, 用户@zhichen523292 |
| YouTube | yt-dlp | ✅ 零配置 |
| Bilibili | bili-cli | ✅ 搜索/热门/排行 |
| GitHub | gh CLI | ✅ 仓库搜索 |
| V2EX | curl API | ✅ 热门话题 |
| Jina Reader | curl | ✅ 免费网页读取 |
| Exa | mcporter MCP | ✅ 语义搜索 |
| RSS | feedparser(venv) | ✅ 订阅源 |

## Twitter 集成关键陷阱

### 1. ct0 必须是完整 160 字符
Cookie-Editor 导出的 x.com `ct0` 值是 **160 hex chars**（可能是多个值拼接），不是标准的 32 hex chars。
- ❌ `ct0[:32]` → 403 `This request requires a matching csrf cookie and header`
- ✅ 完整 160 字符 → 认证通过

### 2. Hermes Redaction 会损坏环境变量
当用 terminal tool 设置 `KEY=value` 时，Hermes 检测到变量名含 `TOKEN`/`KEY`/`AUTH` 等关键词 → 把值替换为 `***` 写入实际环境变量。
- 表现：`os.environ.get('TWITTER_AUTH_TOKEN')` 返回 `'***'`（3 个星号）
- 解决：用 Python subprocess 的 `env=` 参数传值，避免经过 Shell 变量展开
- 验证：检查 `len(value)` 而非 `bool(value)` — 有效 auth_token 是 40 字符

### 3. twitter-cli search 命令已损坏
`twitter search "query"` 返回 HTTP 404（search API endpoint 变更）。
**解决方案**：改用 `twitter feed -n <count> --json` 获取首页时间线。

### 4. Agent Reach doctor 不检测 env 方式
`agent-reach doctor` 只检测 OpenCLI 或浏览器提取的 cookie，不识别通过 `TWITTER_AUTH_TOKEN`+`TWITTER_CT0` 环境变量配置的凭据。
- 即使 `doctor` 显示 "7/13 channels"，Twitter 仍可正常使用

### 5. 调用 twitter-cli 的正确方式
```python
import subprocess, os
env = os.environ.copy()
env['TWITTER_AUTH_TOKEN'] = '<完整40字符>'
env['TWITTER_CT0'] = '<完整160字符>'
r = subprocess.run(
    ['twitter', '-c', 'feed', '-n', '200', '--json'],
    capture_output=True, text=True, env=env, timeout=60
)
```

## 统一调用脚本
`~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py`

```bash
python3 agent_reach_search.py twitter "" 200       # Twitter 时间线 200条
python3 agent_reach_search.py youtube "query" 20    # YouTube 搜索
python3 agent_reach_search.py bilibili "query" 20   # B站搜索
python3 agent_reach_search.py github "query" 20     # GitHub 仓库
python3 agent_reach_search.py v2ex                  # V2EX 热门
python3 agent_reach_search.py web "URL"             # Jina Reader
python3 agent_reach_search.py rss "feed_url" 10    # RSS 订阅
python3 agent_reach_search.py exa "query" 10        # Exa 语义搜索
```

### 凭据加载优先级
1. 环境变量（需验证长度：auth_token=40, ct0=160）
2. `~/.agent-reach/config.yaml`（正则读取，无需 yaml 依赖）

## 安装备忘
- Alibaba Cloud Linux 3 用 `dnf` 而非 `apt`，且 ffmpeg 不在官方源
- pipx 安装到 `~/.local/pipx/venvs/`，需手动 symlink 到 `/usr/local/bin/`
- 统一使用 `~/.agent-reach-venv/bin/activate` 激活 venv
