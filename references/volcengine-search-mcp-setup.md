# 火山豆包搜索 MCP 接入指南

> 验证日期：2026-07-19
> 来源：火山方舟文档 + 实战验证

## 概述

火山引擎 AgentPlan 套餐自带联网搜索 Harness（豆包搜索），通过 MCP Server 接入 Hermes。
与独立的 `byted-web-search` 技能（火山引擎搜索 API）不同，这是 AgentPlan 套餐专属的联网搜索能力。

## 配额（按套餐档位）

| 套餐 | 每月免费搜索次数 |
|------|----------------|
| Small (40元/月) | 50 次 |
| Medium (200元/月) | 150 次 |
| Large (500元/月) | 400 次 |
| Max (1000元/月) | 800 次 |

> 注意：2026年7月1日起，限时免费权益活动结束，恢复上述标准额度。

## config.yaml 配置

在 `mcp_servers:` 下添加：

```yaml
  volcengine-search:
    args:
    - --from
    - git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity
    - mcp-server-askecho-search-infinity
    command: uvx
    enabled: true
    env:
      ASK_ECHO_SEARCH_INFINITY_API_KEY: <你的AgentPlan API Key（ark-开头）>
    tools: {}
```

### ⚠️ 关键陷阱：子目录路径

**官方文档写的路径是错的！**

- 官方文档：`server/askecho_search_infinity`
- 实际正确：`server/mcp_server_askecho_search_infinity`（带 `mcp_` 前缀）

用错路径报错：
```
error: The source distribution has no subdirectory `server/askecho_search_infinity`
```

### API Key

环境变量 `ASK_ECHO_SEARCH_INFINITY_API_KEY` 的值就是 **AgentPlan API Key 本身**（`ark-` 开头那个），不需要另外在控制台申请搜索专用 Key。

## 验证方法

### 1. 测试 MCP 连接

```bash
hermes mcp test volcengine-search
```

期望输出：
```
✓ Connected
✓ Tools discovered: 1
  web_search - 联网搜索 API 调用，支持网页和图片搜索
```

### 2. 命令行手动调用（gateway 重启前）

MCP 工具需要重启 gateway 后才会在新会话中加载为 `mcp__volcengine-search__web_search`。
重启前可通过 subprocess + JSON-RPC 手动调用：

```python
import subprocess, json, os, time

env = os.environ.copy()
env["ASK_ECHO_SEARCH_INFINITY_API_KEY"] = "ark-xxxxx"

proc = subprocess.Popen(
    ["uvx", "--from",
     "git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity",
     "mcp-server-askecho-search-infinity", "--transport", "stdio"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
)

init = json.dumps({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}})
call = json.dumps({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"web_search","arguments":{"Query":"搜索关键词","Count":10,"TimeRange":"OneMonth"}}})

proc.stdin.write(init + "\n"); proc.stdin.flush(); time.sleep(1)
proc.stdin.write(call + "\n"); proc.stdin.flush(); time.sleep(5)
proc.stdin.close()

out = proc.stdout.read()
proc.terminate()
```

### 3. 重启后直接调用

重启 gateway 后，在新会话中 MCP 工具会自动加载：
- 工具名：`mcp__volcengine-search__web_search`
- 参数：`Query`（必填）、`Count`（默认10，最多50）、`SearchType`（web/image）、`TimeRange`（OneDay/OneWeek/OneMonth/OneYear）、`AuthLevel`（0默认/1权威）

**注意参数名首字母大写**：是 `Query` 不是 `query`，`Count` 不是 `count`。

## 首次安装依赖

首次运行 `uvx` 会自动下载依赖（约8MB：cryptography、aiohttp、pydantic-core 等），耗时约30秒。后续运行走缓存，秒启动。

## 与其他火山引擎搜索的区别

| 引擎 | 来源 | 配置方式 | 用途 |
|------|------|---------|------|
| byted-web-search | 火山引擎搜索 API（独立） | 独立技能+API Key | 通用网页搜索，500次/月 |
| volcengine-search (MCP) | AgentPlan 套餐 Harness | MCP Server+AgentPlan Key | AgentPlan 专属联网搜索，50-800次/月 |

两者可以共存，互不抢额度。
