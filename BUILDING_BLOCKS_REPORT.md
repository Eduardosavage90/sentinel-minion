# OpenMinion 0.1.26 Building Blocks Tested & What We Learned

## Building Blocks Exercised
- `Agent` lifecycle (`with Agent(...) as agent:`) and `agent.run()`
- `@tool(min_scope="READ_ONLY", idempotent=True)` with `forced_tools`
- Persistent SQLite session routing (`session_id`)
- Structured exceptions: `ProviderError`, `TurnTimeoutError`, `AgentOutputValidationError`
- Deterministic `echo` provider vs live `groq` provider (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`)

## Findings & Actionable Feedback (Windows / Python 3.12)
1. **CLI vs Runtime Provider Mismatch:** `openminion setup --list-providers` advertises `gemini` and `custom-openai-compatible`, but `Agent` raises `ProviderError: Unknown provider` unless one of the 9 hardcoded runtime IDs (`groq`, `openai`, `openrouter`, etc.) is used.
2. **Per-Agent `model` Config Ignored on Groq:** Setting `agents.<id>.model` in `agents.json` still sends the default `llama-3.3-70b-versatile` (which returns HTTP 404 on current Groq accounts) unless `model=...` is passed directly to `Agent(...)`.
3. **Prefixed `output_type` Validation Error:** When `output_type=AuditReport` is used with Groq, the runtime prefixes the response with `<agent_id>: ` before Pydantic JSON parsing, triggering `AgentOutputValidationError`.
4. **Session Ownership Guard:** Reusing a `session_id` across two different `agent_id` values cleanly raises `TurnRequestError`, confirming strong session isolation.
5. **Closure Judge TPM Sensitivity:** Multi-step tool calls followed by the internal closure judge double token consumption on free-tier providers; adding a `skip_closure_judge` or lightweight judge model option would improve reliability.
