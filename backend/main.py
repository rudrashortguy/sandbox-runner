import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="sandbox-runner")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TIMEOUT_SECONDS = 5
MAX_OUTPUT_CHARS = 10000


class RunResponse(BaseModel):
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool
    error: Optional[str] = None


PYTHON_PREFIX = """import builtins as _builtins

def _sandbox_disabled(*args, **kwargs):
    name = '<unknown>'
    try:
        import inspect
        name = inspect.stack()[0].function
    except Exception:
        pass
    raise RuntimeError(f"builtin '{name}' is disabled in sandbox")

for _name in ('open', 'exec', 'eval', 'input', 'breakpoint', 'compile'):
    _builtins.__dict__[_name] = _sandbox_disabled
del _name, _sandbox_disabled
"""

JS_WRAPPER = """
const vm = require('vm');
const sandbox = {
    console: console,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout,
    Math: Math,
    Date: Date,
    JSON: JSON,
    parseInt: parseInt,
    parseFloat: parseFloat,
    isNaN: isNaN,
    isFinite: isFinite,
    RegExp: RegExp,
    String: String,
    Number: Number,
    Boolean: Boolean,
    Array: Array,
    Object: Object,
    Map: Map,
    Set: Set,
    Promise: Promise,
    Error: Error,
    TypeError: TypeError,
    RangeError: RangeError,
    SyntaxError: SyntaxError,
    Buffer: undefined,
    process: undefined,
    require: undefined,
    module: undefined,
    __dirname: undefined,
    __filename: undefined,
};
vm.createContext(sandbox);
vm.runInContext(code, sandbox, { timeout: %d });
"""


def _run_python(code: str, timeout: int) -> subprocess.CompletedProcess:
    wrapped = PYTHON_PREFIX + "\n" + code
    return subprocess.run(
        [sys.executable, "-c", wrapped],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={"PATH": "/usr/bin:/bin", "HOME": "/tmp"},
    )


def _run_javascript(code: str, timeout: int) -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile(
        suffix=".js", mode="w", delete=False
    ) as f:
        wrapper = JS_WRAPPER % (timeout * 1000)
        f.write(wrapper.replace("code", repr(code)))
        fpath = f.name
    try:
        return subprocess.run(
            ["node", fpath],
            capture_output=True,
            text=True,
            timeout=timeout,
            env={"PATH": "/usr/bin:/bin", "NODE_PATH": ""},
        )
    finally:
        Path(fpath).unlink(missing_ok=True)


LANG_RUNNERS = {
    "python": _run_python,
    "js": _run_javascript,
    "javascript": _run_javascript,
}


@app.get("/health")
async def health():
    return {"status": "ok", "project": "sandbox-runner"}


@app.post("/api/run", response_model=RunResponse)
async def run_code(
    code: str = Form(...),
    language: str = Form("python"),
):
    runner = LANG_RUNNERS.get(language)
    if not runner:
        return RunResponse(
            stdout="",
            stderr="",
            exit_code=-1,
            timed_out=False,
            error=f"Unsupported language: {language}. Use python or js.",
        )

    try:
        proc = runner(code, TIMEOUT_SECONDS)
        return RunResponse(
            stdout=proc.stdout[:MAX_OUTPUT_CHARS],
            stderr=proc.stderr[:MAX_OUTPUT_CHARS],
            exit_code=proc.returncode,
            timed_out=False,
        )
    except subprocess.TimeoutExpired:
        return RunResponse(
            stdout="",
            stderr="",
            exit_code=-1,
            timed_out=True,
            error=f"Execution timed out after {TIMEOUT_SECONDS}s",
        )
    except FileNotFoundError:
        return RunResponse(
            stdout="",
            stderr="",
            exit_code=-1,
            timed_out=False,
            error=f"Runtime not found for {language}. Is it installed?",
        )
    except Exception as e:
        return RunResponse(
            stdout="",
            stderr="",
            exit_code=-1,
            timed_out=False,
            error=str(e),
        )
