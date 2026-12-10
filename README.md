# SentinelMinion - Autonomous Repository Security & SDK Health Auditor

Built on the **OpenMinion 0.1.26 Python SDK** for **Cortensor Hackathon #5**.

## Quick Start
```bash
python -m venv .venv
.venv\Scripts\activate
pip install openminion==0.1.26
python -m unittest discover -s tests -v
python src/sentinel_minion.py . echo
```

## Live Model Run
Set `GROQ_API_KEY` in `.env` and run:
```bash
set SENTINEL_MODEL=qwen/qwen3.8-27b
python src/sentinel_minion.py . live
```
