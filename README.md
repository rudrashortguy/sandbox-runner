# sandbox-runner

Run untrusted Python/JavaScript code in a restricted subprocess with timeout, resource limits, and disabled dangerous builtins.

## How it works

1. **Python sandbox** — the user's code is prefixed with a wrapper that replaces `builtins.open`, `exec`, `eval`, `__import__`, `input`, and `breakpoint` with stubs that raise `RuntimeError`. The combined code runs via `python -c` in a subprocess with a clean environment (`PATH=/usr/bin:/bin`, `HOME=/tmp`)
2. **JavaScript sandbox** — code is placed inside a Node.js `vm.createContext()` sandbox that exposes only safe globals (`console`, `Math`, `Date`, `JSON`, `Array`, etc.) and sets `require`, `process`, `module`, `Buffer` to `undefined`
3. **Timeout** — both runners use subprocess timeout (default 5s). Expired processes are killed by SIGTERM
4. **Output capture** — stdout and stderr are captured, truncated at 10,000 characters each

## Security warnings

- **This is NOT a true security sandbox.** Python's builtin stubs can be bypassed by a determined attacker (e.g., `type(open)(...)` or `object.__subclasses__()`). Node's `vm` module is explicitly documented as not secure for running untrusted code
- The subprocess runs as the same OS user as the server — file system access is restricted but not eliminated
- For production use, containerize the runner (Docker with `--read-only --cap-drop=ALL`) or use gVisor/Firecracker micro-VMs
- The 5s timeout prevents long-running CPU abuse but does not limit memory — use `ulimit` or `resource` module for stricter enforcement

## API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/run` | Execute code and return output |

### POST /api/run

- `code`: source code string
- `language`: `"python"` or `"js"` (or `"javascript"`)

Returns `stdout`, `stderr`, `exit_code`, `timed_out` (boolean), and `error` (string, if any).

## Limitations

- No file I/O, network access, or subprocess creation from sandboxed code
- Max execution time: 5 seconds
- Max output size: 10,000 characters per stream
- JS runner requires Node.js installed on the server
- Memory is not explicitly limited at the subprocess level

## Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
