# 就地改文件：本环境可靠写法

## 踩坑（2026-07 实测）
`execute_code` 里的 `write_file()` **不会落盘到真实文件系统** —— 它写进 sandbox 副本，函数返回 "written len=..." 但真实文件字节数不变，下一拍 `python3 agent_reach_search.py` 跑的还是旧代码（本 session 改 Exa 函数、新建 tvly_zh.py 都中过招）。
另：`patch` 工具对含转义引号（`\"`）的 .py 块会报 "Escape-drift detected" 失败。

## 可靠写法（优先用 terminal）
1. **整文件重写/补丁**：terminal heredoc，绝不在 execute_code 里调 write_file 改真实脚本。
   ```bash
   python3 - <<'PYEOF'
   p="scripts/agent_reach_search.py"
   s=open(p,encoding="utf-8").read()
   old='''....'''   # 用三引号+唯一锚点
   new='''....'''
   assert old in s, "old block not found"
   open(p,"w",encoding="utf-8").write(s.replace(old,new))
   PYEOF
   python3 -m py_compile <file> && echo syntax OK
   ```
2. **新建脚本**：terminal `cat > path <<'PYEOF' ... PYEOF`，落盘后用 `ls -la` + `py_compile` 确认真写入。
3. **改 .md（不含诡异转义）**：用 `patch` 工具（mode=replace）最稳；含 `\"` 反斜杠转义的 .py 块改走上面的 python heredoc。

## 验证铁律
改完**必须实跑**对应命令确认行为变了（如 `python3 agent_reach_search.py exa "x"` 看返回），不能只看 "written" 输出。本 session 改 agent_reach_search.py 的 v2ex/exa 两函数时就因没先落盘白跑了一轮。
