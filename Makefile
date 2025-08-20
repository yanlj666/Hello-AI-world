.PHONY: setup smoke api eval
setup:
\tpython -m venv .venv && . .venv/bin/activate && pip install -U pip && pip install -r requirements.txt
smoke:
\tpython scripts/smoke.py
api:
\tuvicorn service.api:app --reload --port 7001
eval:
\tpython -m evals.runner
