import os, sys, importlib.util

def ok(msg): print("✅", msg)
def warn(msg): print("⚠️ ", msg)
def bad(msg): print("❌", msg)

def check_python():
    v = sys.version_info
    ok(f"Python {v.major}.{v.minor}.{v.micro}")

def check_requirements():
    mods = ["fastapi", "uvicorn", "rank_bm25", "pandas", "numpy", "loguru"]
    missing = []
    for m in mods:
        if importlib.util.find_spec(m) is None:
            missing.append(m)
    if missing:
        bad("缺少依赖：" + ", ".join(missing))
    else:
        ok("依赖加载正常")

def check_config():
    path = "config/settings.yaml"
    if os.path.exists(path):
        ok("已找到配置：" + path)
    else:
        warn("未找到 config/settings.yaml（可先用 example 模板运行）")

if __name__ == "__main__":
    check_python()
    check_requirements()
    check_config()
    ok("环境就绪，可启动 API： uvicorn service.api:app --reload --port 7001")
