# 零基础手把手操作手册（Week 1）

本文带你一步步完成：环境安装 → 拉起项目 → 本地 API 调试 → 首次评测占位。

---

## 0. 你需要准备什么
- **操作系统**：Windows 10/11、macOS、或主流 Linux 都行
- **Python**：建议 3.10–3.11（命令 `python --version` 或 `py --version` / `python3 --version`）
- **Git（可选）**：用于版本管理（`git --version`）
- **VS Code（推荐）**：便于编辑与运行

> 若 `python` 命令无效：
> - macOS/Linux 用 `python3`
> - Windows 用 `py` 或安装 Python 时勾选“Add to PATH”。

---

## 1. 获取项目
你可以直接下载压缩包（本聊天窗口的下载链接），解压后得到 `claims-agent-starter/`。  
如果你喜欢 Git：
```bash
git init claims-agent-starter && cd claims-agent-starter
# 把当前目录内容提交到仓库（可选）
git add . && git commit -m "init"
```

---

## 2. 创建并激活虚拟环境（很重要）
隔离依赖，避免污染系统环境。

**macOS / Linux：**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell：**
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

激活成功后，命令行前面会出现 `(.venv)` 前缀。

---

## 3. 安装依赖
```bash
pip install -r requirements.txt
```

> 若下载缓慢：可以换官方源或使用镜像（例如 `-i https://pypi.org/simple`）。

---

## 4. 配置 API Key
复制模板并填写：
```bash
# macOS/Linux
cp config/settings.example.yaml config/settings.yaml
# Windows
copy config\settings.example.yaml config\settings.yaml
```

用编辑器打开 `config/settings.yaml`，把 `YOUR_KEY` 替换成你实际的密钥；`provider` 先填你可用的（如 `qwen`）。

---

## 5. 运行自检（smoke test）
```bash
python scripts/smoke.py
```
看到 “✅ 环境就绪” 即可。若报错，依据提示修复（常见是 Python 版本、依赖安装失败、配置文件缺失）。

---

## 6. 启动最小 API
```bash
uvicorn service.api:app --reload --port 7001
```
浏览器打开 http://127.0.0.1:7001/docs 可见自动生成的交互文档（Swagger）。

**命令行测试：**
```bash
curl -X POST http://127.0.0.1:7001/answer \
  -H "Content-Type: application/json" \
  -d '{"question":"我报案后资料不全还能赔吗？"}'
```

你将得到一份占位回答与示例引用。

---

## 7. 评测占位（先跑通流程，不花钱）
`data/eval/eval_static.jsonl` 里已经有 5 条示例；你可以先运行：
```bash
python -m evals.runner
```
当前是占位实现：会统计样本数并打印 TODO 列表，后续我们再接入真正的检索与模型调用。

---

## 8. 目录速览（新手只需看加粗项）
```
claims-agent-starter/
  **README.md / BEGINNER_GUIDE.md**   # 入门手册
  **requirements.txt**                # 依赖
  config/
    settings.example.yaml             # 配置模板（复制成 settings.yaml 后填 key）
  **service/api.py**                  # 最小 /answer 接口
  models/call_model.py                # 统一模型适配（首周为占位实现）
  retriever/bm25_store.py             # 最小 BM25
  pipeline/guardrails.py              # 禁词/引用检查
  evals/metrics.py                    # 指标函数（F1 等）
  evals/runner.py                     # 评测脚本骨架
  data/eval/eval_static.jsonl         # 基准评测样本（示例5条）
  scripts/build_index.py              # 文档清洗与建索引脚本骨架
  scripts/smoke.py                    # 环境自检
  logs/traces/                        # 日志输出目录
```

---

## 9. 常见报错速查
- `pip: command not found`：虚拟环境未激活或 Python 安装未加入 PATH。
- `uvicorn: command not found`：依赖未安装在当前环境；确认 `(.venv)` 前缀在。
- `PermissionError`（Windows 激活 venv）：以管理员权限打开 PowerShell 或执行 `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` 后重试。
- 端口冲突：把 `--port 7001` 改成别的，如 `7010`。

---

## 10. 下一步（Week 1 目标）
- D1：跑通上面 1–6 步；提交一次 Git；截图保存接口调用成功画面。
- D2：把 eval 集合扩充到 50 条，完善 `evals/runner.py` 的批跑与缓存。
- D3：实现/接入 `evals/metrics.py` 并生成 `reports/baseline_v1.md`。

祝你首周就把“可见产物”揣进简历里！
