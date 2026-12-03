# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Smoke test of the agent setup (WR-010): is the MCP registration usable, and does confirmation work for Copilot CLI?

  uv run python tools/smoke.py [--workspace DIR]

Reads the registration the client would read (`.mcp.json`, then `.github/mcp.json`, in the workspace; without one the
default `uv run` commands are used), starts both servers over stdio exactly as configured, and checks:
  - the expected tools are listed;
  - `approval_status` answers;
  - `record_decision` with an unknown element ID is rejected before any human is asked (no log entry, no prompt), which
    proves the tool path and the error reporting;
  - the confirmation settings suit a client without elicitation (Copilot CLI): SPECFLOW_CONFIRM_MODE `oob` or `auto`,
    a server `timeout` above SPECFLOW_CONFIRM_TIMEOUT, and an SSH signing key for the confirmation shell.
It never creates a decision or a proposal. Exit code is non-zero if a check fails; warnings do not fail.
"""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)

CODE_ROOT = Path(__file__).resolve().parent.parent
EXPECTED = {"model-mcp": {"validate", "trace", "propose_patch", "record_decision", "get_decision"},
            "spec-mcp": {"run", "coverage", "propose_patch", "record_decision", "get_decision"}}
SERVER_FILE = {"model-mcp": "mcp_model.py", "spec-mcp": "mcp_spec.py"}


def find_config(workspace):
    for rel in (".mcp.json", ".github/mcp.json"):
        f = workspace / rel
        if f.exists():
            return f, json.loads(f.read_text(encoding="utf-8")).get("mcpServers", {})
    return None, {}


def server_entry(name, servers, workspace):
    if name in servers:
        e = servers[name]
        return {"command": e["command"], "args": e.get("args", []), "env": e.get("env", {}), "timeout": e.get("timeout"),
                "configured": True}
    return {"command": "uv", "args": ["run", "--project", str(CODE_ROOT), "python", str(CODE_ROOT / "tools" / SERVER_FILE[name])],
            "env": {"SPECFLOW_ROOT": str(workspace)}, "timeout": None, "configured": False}


def confirm_settings(entry):
    """Findings about the confirmation settings of one server entry: (level, message) tuples."""
    env = entry["env"]
    out = []
    mode = env.get("SPECFLOW_CONFIRM_MODE", "elicit")
    if mode == "elicit":
        out.append(("warn", "SPECFLOW_CONFIRM_MODE is 'elicit' (default): Copilot CLI cannot answer elicitation; set 'oob' or 'auto'"))
    elif mode not in ("oob", "auto"):
        out.append(("fail", f"invalid SPECFLOW_CONFIRM_MODE {mode!r}"))
    wait = int(env.get("SPECFLOW_CONFIRM_TIMEOUT", 300 if mode in ("oob", "auto") else 120))
    if entry["timeout"] is None:
        hint = f"set \"timeout\": {(wait + 60) * 1000}"
        out.append(("warn", f"no client 'timeout' on the server entry; the client may abort before the {wait} s confirmation wait ends (-32001); {hint}"))
    elif entry["timeout"] <= wait * 1000:
        out.append(("fail", f"client timeout {entry['timeout']} ms is not above SPECFLOW_CONFIRM_TIMEOUT ({wait} s)"))
    if "SPECFLOW_ROOT" not in env:
        out.append(("warn", "SPECFLOW_ROOT is not set in the server env; the tool checkout is used as the workspace"))
    return out


async def probe(name, entry, workspace):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {**os.environ, **entry["env"]}
    findings = []
    params = StdioServerParameters(command=entry["command"], args=entry["args"], env=env, cwd=str(workspace))
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = {t.name for t in (await s.list_tools()).tools}
        missing = EXPECTED[name] - tools
        findings.append(("fail", f"missing tools: {', '.join(sorted(missing))}") if missing else ("ok", f"{len(tools)} tools listed"))
        res = await s.call_tool("approval_status", {})
        findings.append(("fail", "approval_status failed") if res.is_error else ("ok", "approval_status answers"))
        stage = "model" if name == "model-mcp" else "spec"
        res = await s.call_tool("record_decision", {"stage": stage, "kind": "qa", "participants": ["smoke"], "question": "smoke",
                                                    "decision": "smoke", "rationale": "smoke", "affected": ["ZZ-999"]})
        text = "".join(c.text for c in res.content)
        ok = res.is_error and "unknown element" in text
        findings.append(("ok", "record_decision reports errors (unknown element rejected before any prompt)") if ok
                        else ("fail", f"record_decision did not reject an unknown element: {text[:200]}"))
    return findings


def main(argv):
    workspace = Path(argv[argv.index("--workspace") + 1]).resolve() if "--workspace" in argv else Path(
        os.environ.get("SPECFLOW_ROOT", CODE_ROOT)).resolve()
    cfg, servers = find_config(workspace)
    print(f"workspace: {workspace}\nregistration: {cfg or 'none found (using default commands)'}")
    failed = False

    def show(level, msg, prefix=""):
        nonlocal failed
        failed |= level == "fail"
        print(f"  {level.upper():5} {prefix}{msg}")

    for name in EXPECTED:
        print(name)
        entry = server_entry(name, servers, workspace)
        if cfg and not entry["configured"]:
            show("fail", "not registered in the client configuration")
            continue
        for level, msg in confirm_settings(entry):
            show(level, msg)
        try:
            for level, msg in asyncio.run(asyncio.wait_for(probe(name, entry, workspace), 90)):
                show(level, msg)
        except (OSError, TimeoutError, RuntimeError, ExceptionGroup) as e:
            while isinstance(e, ExceptionGroup):
                e = e.exceptions[0]
            show("fail", f"server did not start or answer: {type(e).__name__}: {e}"[:300])
    key = subprocess.run(["git", "config", "user.signingkey"], cwd=workspace, capture_output=True, text=True, check=False).stdout.strip()
    print("confirmation shell")
    show("ok", f"git user.signingkey is set ({key})") if key else show(
        "warn", "git user.signingkey is not set; start the shell with confirm_oob.py --key <ssh key>")
    print("FAILED" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
