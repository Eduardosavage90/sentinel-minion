import json, os, re, sys, time
from pathlib import Path
from pydantic import BaseModel, Field
import openminion
from openminion import Agent, AgentOutputValidationError, ProviderError, TurnTimeoutError, tool

SECRET_PATTERNS = [
    (r'AIza[0-9A-Za-z_\-]{35}', 'Google/Gemini API key'),
    (r'AQ\.[A-Za-z0-9_\-]{30,}', 'Google AI Studio token'),
    (r'ghp_[A-Za-z0-9]{30,}', 'GitHub Personal Access Token'),
    (r'sk-[A-Za-z0-9]{20,}', 'OpenAI-style secret key'),
]

class AuditFinding(BaseModel):
    severity: str = Field(description='HIGH, MEDIUM, or LOW')
    file: str
    issue: str
    recommendation: str

class AuditReport(BaseModel):
    repository: str
    risk_score: int = Field(ge=0, le=100)
    summary: str
    findings: list[AuditFinding]

@tool(min_scope='READ_ONLY', idempotent=True, tags=('security', 'filesystem'))
def scan_repository_files(target_dir: str = '.') -> str:
    root = Path(target_dir).resolve()
    findings, scanned = [], 0
    ignore = {'.git', '.venv', 'node_modules', '__pycache__', '.openminion'}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ignore]
        for fn in fns:
            fp = Path(dp) / fn
            rel = str(fp.relative_to(root))
            if fn == '.env':
                gi = root / '.gitignore'
                gi_txt = gi.read_text(encoding='utf-8', errors='ignore') if gi.exists() else ''
                if '.env' not in gi_txt:
                    findings.append({'severity': 'HIGH', 'file': rel, 'issue': '.env present without .gitignore rule'})
                continue
            if fp.suffix.lower() not in {'.py', '.js', '.ts', '.json', '.yml', '.yaml', '.toml', '.txt', '.md'}:
                continue
            scanned += 1
            txt = fp.read_text(encoding='utf-8', errors='ignore')
            for pat, lbl in SECRET_PATTERNS:
                if re.search(pat, txt):
                    findings.append({'severity': 'HIGH', 'file': rel, 'issue': f'Exposed secret: {lbl}'})
            if fp.suffix == '.py' and re.search(r'\b(eval|exec)\s*\(', txt):
                findings.append({'severity': 'MEDIUM', 'file': rel, 'issue': 'Dynamic sink eval/exec'})
    return json.dumps({'root': str(root), 'files_scanned': scanned, 'raw_findings': findings})

@tool(min_scope='READ_ONLY', idempotent=True, tags=('diagnostics', 'runtime'))
def inspect_openminion_runtime() -> str:
    return json.dumps({'openminion_version': getattr(openminion, '__version__', 'unknown'), 'python_version': sys.version.split()[0], 'platform': sys.platform})

def load_dotenv(path: str = '.env') -> None:
    p = Path(path)
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.strip().startswith('#'):
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())

def run_audit(target_dir: str = '.', mode: str = 'live', session_id: str = '') -> dict:
    load_dotenv()
    cfg = 'agents.echo.json' if mode == 'echo' else 'agents.json'
    aid = 'sentinel-echo' if mode == 'echo' else 'sentinel'
    t0 = time.perf_counter()
    runtime_info = inspect_openminion_runtime()
    scan_raw = json.loads(scan_repository_files(target_dir)); scan_info = {'files_scanned': scan_raw['files_scanned'], 'finding_count': len(scan_raw['raw_findings']), 'categories': [f['issue'].split(':')[0] for f in scan_raw['raw_findings']]}
    prompt = f'Return concise security audit JSON (keys: repository, risk_score, summary, findings) for runtime={runtime_info} and scan={scan_info}'
    kw = dict(instructions='Be brief. Call scan_repository_files once and return JSON {repository, risk_score, summary, findings}. ', config_path=cfg, agent_id=aid, tools=[scan_repository_files, inspect_openminion_runtime],  session_id=session_id)
    if mode != 'echo':
        kw['model'] = os.environ.get('SENTINEL_MODEL', 'openai/gpt-oss-20b')
        kw['instructions'] += ' Respond ONLY with valid JSON matching keys: repository (str), risk_score (int 0-100), summary (str), findings (list of {severity, file, issue, recommendation}).'
    try:
        with Agent(**kw) as agent:
            res = agent.run(prompt)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        raw = (res.text.split(':', 1)[-1] if res.text.startswith('sentinel:') else res.text).replace(chr(96)*3+'json', '').replace(chr(96)*3, '').strip()
        try:
            out = AuditReport.model_validate_json(raw).model_dump()
        except Exception:
            out = {'raw_text': raw}
        return {'status': 'ok', 'mode': mode, 'elapsed_ms': ms, 'session_id': res.session_id, 'result': out}
    except (ProviderError, TurnTimeoutError, AgentOutputValidationError) as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return {'status': 'handled_error', 'mode': mode, 'elapsed_ms': ms, 'error_type': type(exc).__name__, 'error': str(exc)}

if __name__ == '__main__':
    t = sys.argv[1] if len(sys.argv) > 1 else '.'
    m = sys.argv[2] if len(sys.argv) > 2 else 'live'
    print(json.dumps(run_audit(t, mode=m), indent=2, ensure_ascii=False))
