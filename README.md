# 理赔专家答疑 Agent — 初学者入门包（Week 1）

这是一套可直接运行的最小脚手架，帮助你在**没有生产数据**的情况下，先跑通：
- 目录结构与依赖安装
- 最小 /answer API（FastAPI）
- 基础评测数据集占位与脚本骨架
- 日志与配置文件模板

## 快速开始（TL;DR）
```bash
# 1) 进入项目目录
cd claims-agent-starter

# 2) 创建并激活虚拟环境（macOS/Linux）
python3 -m venv .venv && source .venv/bin/activate
# Windows PowerShell：
# py -m venv .venv
# .\.venv\Scripts\Activate.ps1

# 3) 安装依赖
pip install -r requirements.txt

# 4) 复制配置模板并填写你的 API Key
cp config/settings.example.yaml config/settings.yaml
# Windows:
# copy config\settings.example.yaml config\settings.yaml

# 5) 运行自检
python scripts/smoke.py

# 6) 启动最小 API 服务
uvicorn service.api:app --reload --port 7001

# 7) 测试调用
curl -X POST http://127.0.0.1:7001/answer -H "Content-Type: application/json" -d "{\"question\": \"我资料补齐后还能赔吗？\"}"
```

更多细节见根目录的《BEGINNER_GUIDE.md》。
