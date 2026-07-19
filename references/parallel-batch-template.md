# 并行批处理模板（非 Camofox 引擎）

> 本模板在 2026-07-19 搜索"火山引擎 AgentPlan"时验证可行，9 个非 Camofox 引擎一次性跑完。

## 模板代码

```python
import subprocess, json

query_cn = "<中文查询>"
query_en = "<英文查询>"

# 非Camofox引擎并行（Camofox channel 不能放进同一批次！）
engines = {
    "baidu": f'python3 ~/.hermes/skills/baidu-search/scripts/search.py \'{{"query":"{query_cn}","count":50}}\'',
    "byted": f'python3 ~/.hermes/skills/byted-web-search/scripts/web_search.py "{query_cn}" -c 50 --time-range OneMonth',
    "anysearch": f'python3 ~/.hermes/skills/anysearch/scripts/anysearch_cli.py search "{query_en}" --max_results 20',
    "tavily": f'python3 ~/.hermes/skills/search/search-priority/scripts/tvly_zh.py "{query_cn}" 20 advanced',
    "github": f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py github "{query_en}" 20',
    "v2ex": f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py v2ex',
    "youtube": f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py youtube "{query_en}" 10',
    "bilibili": f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py bilibili "{query_cn}" 20',
    "exa": f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py exa "{query_en}" 10',
}

results = {}
for name, cmd in engines.items():
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        out = r.stdout[:3000] if r.stdout else ""
        err = r.stderr[:500] if r.stderr else ""
        results[name] = {"exit": r.returncode, "out": out, "err": err}
    except subprocess.TimeoutExpired:
        results[name] = {"exit": -1, "out": "", "err": "timeout 60s"}
    except Exception as e:
        results[name] = {"exit": -1, "out": "", "err": str(e)}

for name, r in results.items():
    print(f"\n{'='*60}")
    print(f"[{name}] exit={r['exit']}")
    if r['out']:
        print(r['out'][:2000])
    if r['err']:
        print(f"  ERR: {r['err'][:300]}")
```

## Camofox 引擎（串行跑，单独批次）

```python
# Twitter/微博/小红书 必须串行，不能放进上面的并行批次
for ch, q in [("twitter", query_en), ("weibo", query_cn), ("xiaohongshu", query_cn)]:
    cmd = f'python3 ~/.hermes/skills/search/search-priority/scripts/agent_reach_search.py {ch} "{q}" 30'
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
    print(f"[{ch}] {r.stdout[:2000]}")
```

## 实测要点

- `subprocess.run(shell=True)` 在本环境可用（execute_code 沙箱允许）
- `capture_output=True, text=True` 拿到 stdout/stderr 字符串
- stdout 截断 3000 字符（回灌到 LLM context 前的预览），stderr 截断 500
- timeout=60 对大部分引擎够用；Camofox 渠道用 120 秒
- 返回后按引擎分组打印，一眼看出哪个挂了
- **百度引擎需要 `BAIDU_API_KEY` 环境变量**，未配置会报"未设置 API Key"（2026-07-19 状态：未配置）
