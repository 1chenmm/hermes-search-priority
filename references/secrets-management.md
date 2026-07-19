# API Key 安全写入指南

## 问题：Shell 特殊字符导致 Key 截断

当 API Key 包含 `$`, `!`, `\`, `/`, `&` 等特殊字符时，shell `echo` / heredoc 会解释或截断它们。

## 正确做法：用 Python 写入

### 方法 1：临时 Python 内联脚本

```bash
python3 -c "
key = '实际的APIKey内容'
with open('~/.hermes/.env', 'a') as f:
    f.write('KEY_NAME=*** + key + '\n')
"
```

注意：如果 Key 本身包含 `'` 单引号，需用转义 `\'` 或改用双引号包裹。

### 方法 2：写临时 .py 文件再执行

```bash
cat > /tmp/write_key.py << 'PYEOF'
key = '实际的APIKey内容'
with open('~/.hermes/.env', 'a') as f:
    f.write('KEY_NAME=*** + key + '\n')
print('✅ 写入完成')
PYEOF
python3 /tmp/write_key.py && rm /tmp/write_key.py
```

`'PYEOF'` 带引号可防止 heredoc 内变量展开和转义。

## 不要这样做

```bash
# ❌ shell echo 会截断含 $ 的 Key
echo 'KEY=$pecial!Char' >> .env        # $pecial! → 空或错误

# ❌ shell printf 也有同样问题
printf '%s\n' "KEY=$pecial!Char" >> .env
```

## 验证写入正确性

```bash
# 检查字符数
grep KEY_NAME ~/.hermes/.env | wc -c

# 或直接 cat 看内容（注意终端显示可能隐藏特殊字符）
grep KEY_NAME ~/.hermes/.env
```

## 技能目录本地 .env

有些搜索脚本（如 byted-web-search）会优先读取技能目录下的 `.env` 文件：

```bash
# 技能级.env（脚本启动时自动加载）
echo 'WEB_SEARCH_API_KEY=*** > ~/.hermes/skills/byted-web-search/.env

# 全局.env（Hermes 启动时加载，子进程继承）
echo 'WEB_SEARCH_API_KEY=*** >> ~/.hermes/.env
```

最佳实践：**两个都写**，技能级保证脚本独立可用，全局级保证 Hermes 子进程继承。
