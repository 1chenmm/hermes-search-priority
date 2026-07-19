# Credential & Environment Pitfalls

## 1. Hermes 红文系统污染
Hermes 的 secret redaction 会在终端输出中把 API key 替换为 `***`，
但在某些情况下会**把 `***` 写进实际文件内容**（.env / config.yaml），
导致后续读取时拿到的是字面量 `***` 而非真实值。

**症状**： `os.environ.get('SOME_KEY')` 返回 `"***"`（3个星号，长度3）。

**根治**：
- 永远不要用 bash 直接写含 key 的 .env 行 — 用 Python 读写文件绕过 redaction
- 从 .env 读取 key 后加长度校验：`if len(value) < 10:  # 被污染了，回退到 config 文件`
- 从文件读取 key 时用正则/YAML 解析，不用 `source .env`

## 2. Twitter 凭据坑
### ct0 长度异常
从 Cookie-Editor 导出的 `ct0` 可能长达 **160 个十六进制字符**（非标准 32 位）。
必须使用完整的 160 字符值，截断会导致 CSRF 校验失败：
```
error code 353: "This request requires a matching csrf cookie and header"
```

### search 命令不可用
twitter-cli v0.8.5 的 `twitter search` 返回 HTTP 404（API 端点变更）。
替代方案：`twitter feed -n <数量> --json`（首页时间线，返回最新推文）。

### 环境变量传递
在 bash 中设置环境变量时，`TWITTER_AUTH_TOKEN=值 twitter -c feed` 可能因为
redaction 系统拦截导致实际值变为 `***`。
**正确做法**：在 Python subprocess.run() 中通过 `env=dict` 参数传递。

## 3. Google CSE
- CSE ID 不绑定 GCP 项目（只是搜索引擎配置）
- API Key 必须在创建它的项目中启用 Custom Search API
- 项目 70600963998 是 CSE 原始项目，项目 1021858899767 是新 key 的项目
- 新增 key 后可能需要等几分钟生效

## 4. Agent Reach 脚本路径
- 统一脚本：`~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py`
- 各渠道由脚本内函数处理，失败自动尝试 fallback
- Twitter 超时：200条设 60s，其他 30s
