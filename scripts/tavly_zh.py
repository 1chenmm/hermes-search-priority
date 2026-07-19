#!/usr/bin/env python3
"""Tavily 中文搜索增强包装。

问题: tvly 对纯中文 query 命中差（返回不相关内容）。
方案: 检测中文占比，若较高则追加英文同义词/翻译一起搜，提高命中率。

用法:
  python3 tavly_zh.py "<query>" [max_results] [depth]
  # 例: python3 tavly_zh.py "免费大模型API" 10 advanced

依赖: tvly CLI（已认证），透传 --json 输出。
"""
import sys
import subprocess

# 轻量中文 -> 英文同义词映射（覆盖常见搜索场景，按需扩展）
ZH_EN_SYNONYMS = {
    "免费": "free",
    "大模型": "LLM large language model",
    "模型": "model",
    "API": "API",
    "接口": "API",
    "白嫖": "free",
    "搜索": "search",
    "新闻": "news",
    "教程": "tutorial guide",
    "文档": "documentation docs",
    "对比": "comparison vs",
    "评测": "benchmark review",
    "开源": "open source",
    "部署": "deploy deployment",
    "代理": "proxy",
    "中转": "gateway proxy",
    "速度": "speed latency",
    "推理": "inference",
    "训练": "training",
    "提示词": "prompt",
    "智能体": "agent",
    "编程": "coding code",
    "本地": "local self-hosted",
    "云端": "cloud",
    "价格": "price pricing cost",
    "限额": "rate limit quota",
    "额度": "quota credits",
    "图像": "image",
    "视频": "video",
    "语音": "speech voice",
    "翻译": "translation",
    "数据库": "database",
    "向量": "vector embedding",
}

# 整体短语翻译（命中整句时直接用，优先级高于逐词）
ZH_EN_PHRASES = {
    "免费大模型API": "free LLM API",
    "免费大模型": "free large language model",
    "大模型API": "LLM API",
    "白嫖API": "free API",
    "人工智能": "artificial intelligence AI",
    "机器学习": "machine learning",
    "深度学习": "deep learning",
    "自然语言处理": "NLP natural language processing",
    "最新消息": "latest news",
    "今日新闻": "today news",
    "今日科技新闻": "today tech news",
}


def is_mostly_chinese(text, threshold=0.3):
    """中文占比超过 threshold 视为中文 query。"""
    if not text:
        return False
    cjk = sum(1 for ch in text if '一' <= ch <= '鿿')
    return (cjk / max(1, len(text))) >= threshold


def build_augmented_query(query):
    """返回 (final_query, was_augmented)。"""
    q = query.strip()
    if not is_mostly_chinese(q):
        return q, False  # 本来就英文/混排，原样搜

    # 1) 整句短语优先
    for ph, en in ZH_EN_PHRASES.items():
        if ph in q:
            return f"{q} {en}", True

    # 2) 逐词同义词拼接
    extras = []
    for zh, en in ZH_EN_SYNONYMS.items():
        if zh in q and en not in extras:
            extras.append(en)
    if extras:
        return f"{q} {' '.join(extras)}", True

    # 3) 没法翻译，原样搜（不影响现有行为）
    return q, False


def main():
    if len(sys.argv) < 2:
        print("Usage: tvly_zh.py <query> [max_results] [depth]", file=sys.stderr)
        sys.exit(1)
    query = sys.argv[1]
    max_results = sys.argv[2] if len(sys.argv) > 2 else "10"
    depth = sys.argv[3] if len(sys.argv) > 3 else "advanced"

    final_query, augmented = build_augmented_query(query)
    cmd = ["tvly", "search", final_query,
           "--max-results", str(max_results),
           "--depth", depth, "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout or proc.stderr
    if augmented:
        # 在 JSON 前加一行注释说明做了增强（不影响 JSON 解析，因 JSON 首字符为 {）
        sys.stderr.write(f"[tavly_zh] 中文增强: '{query}' -> '{final_query}'\n")
    sys.stdout.write(out)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
