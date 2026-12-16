# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Out-of-band human confirmation (DR-032) for clients that cannot answer MCP elicitation.

Server side: a state-changing tool call stores a pending request in .specflow/pending/ and waits. The human decides in a
separate terminal, outside the agent session, with their own SSH key; only a signature from a key in approvals/keys whose
principal holds a role in approvals/roles.json counts. The signed text binds the decision to the request ID and the exact
message, so a signature cannot be replayed for another request or message.

Human side:
  uv run python tools/confirm_oob.py                     # interactive shell: polls for requests, approve/deny/skip each
  uv run python tools/confirm_oob.py list
  uv run python tools/confirm_oob.py approve <id> [--key ~/.ssh/id_ed25519]
  uv run python tools/confirm_oob.py deny <id> [--key ...]
Needs an interactive terminal and the signing key (git config user.signingkey if --key is omitted).
"""
import argparse
import asyncio
import contextlib
import hashlib
import json
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import specflow_core as core

NAMESPACE = "specflow-confirm"
POLL_SECONDS = 0.5


def pending_dir(ws):
    return ws.root / ".specflow" / "pending"


def payload(request_id, message, decision):
    digest = hashlib.sha256(message.encode("utf-8")).hexdigest()
    return f"{NAMESPACE}\nid={request_id}\nmessage-sha256={digest}\ndecision={decision}\n"


def _allowed_signers(ws):
    roles = json.loads((ws.root / "approvals/roles.json").read_text(encoding="utf-8")) \
        if (ws.root / "approvals/roles.json").exists() else {}
    lines = []
    for k in sorted((ws.root / "approvals/keys").glob("*.pub")):
        parts = k.read_text(encoding="utf-8").split()
        if len(parts) >= 2 and roles.get(k.stem):
            lines.append(f'{k.stem} namespaces="{NAMESPACE}" {parts[0]} {parts[1]}')
    return lines


def verify(ws, request_id, message, decision, signature):
    """Return the signer principal if `signature` is a valid signature of this request and decision, else None."""
    signers = _allowed_signers(ws)
    if not signers:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        allowed, sig = Path(tmp) / "allowed_signers", Path(tmp) / "sig"
        allowed.write_text("\n".join(signers) + "\n", encoding="utf-8")
        sig.write_text(signature, encoding="utf-8")
        text = payload(request_id, message, decision)
        found = subprocess.run(["ssh-keygen", "-Y", "find-principals", "-s", str(sig), "-f", str(allowed)],
                               capture_output=True, text=True, check=False)
        for principal in found.stdout.split():
            ok = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", principal, "-n", NAMESPACE,
                                 "-s", str(sig)], input=text, capture_output=True, text=True, check=False)
            if ok.returncode == 0:
                return principal
    return None


def verify_with_key(principal, public_key, request_id, message, decision, signature):
    """True if `signature` was made by `public_key` (an `ssh-ed25519 AAAA…` line) for this request and decision. Used for
    entries that were signed with a key that may have been removed or replaced since (WR-018); no role is looked up."""
    parts = public_key.split()
    if len(parts) < 2:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        allowed, sig = Path(tmp) / "allowed_signers", Path(tmp) / "sig"
        allowed.write_text(f'{principal} namespaces="{NAMESPACE}" {parts[0]} {parts[1]}\n', encoding="utf-8")
        sig.write_text(signature, encoding="utf-8")
        ok = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", principal, "-n", NAMESPACE, "-s", str(sig)],
                            input=payload(request_id, message, decision), capture_output=True, text=True, check=False)
    return ok.returncode == 0


def create_request(ws, message, timeout):
    request_id = secrets.token_hex(8)
    d = pending_dir(ws)
    d.mkdir(parents=True, exist_ok=True)
    now = time.time()
    (d / f"{request_id}.json").write_text(json.dumps(
        {"id": request_id, "message": message, "created": now, "expires": now + timeout}), encoding="utf-8")
    return request_id


def _cleanup(ws, request_id):
    for f in pending_dir(ws).glob(f"{request_id}.*"):
        f.unlink(missing_ok=True)


HEARTBEAT = "shell.alive"
HEARTBEAT_GRACE = 15.0
START_COMMAND = "uv run python tools/confirm_oob.py"


def beat(ws):
    """Mark the confirmation shell as running; called by the human's shell on every poll."""
    d = pending_dir(ws)
    d.mkdir(parents=True, exist_ok=True)
    (d / HEARTBEAT).write_text(str(time.time()), encoding="utf-8")


def shell_seen_since(ws, since):
    """True if a confirmation shell signalled that it was running at or after `since` (minus a grace period)."""
    f = pending_dir(ws) / HEARTBEAT
    try:
        return float(f.read_text(encoding="utf-8")) >= since - HEARTBEAT_GRACE
    except (OSError, ValueError):
        return False


async def confirm(ctx, message, timeout, ws=None):
    """Wait for a signed human decision; any outcome other than a valid signed approval aborts the call."""
    ws = ws or core.Workspace()
    started = time.time()
    request_id = create_request(ws, message, timeout)
    hint = (f"confirmation {request_id} pending: in a separate terminal run '{START_COMMAND}' "
            f"(or '... confirm_oob.py approve {request_id}')")
    if not shell_seen_since(ws, started):
        hint = "no confirmation terminal appears to be running; " + hint
    with contextlib.suppress(Exception):  # a missing log channel must not block the wait
        if ctx is not None:
            await ctx.info(hint)
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            for decision in ("deny", "approve"):
                f = pending_dir(ws) / f"{request_id}.{decision}.sig"
                if f.exists() and (principal := verify(ws, request_id, message, decision, f.read_text(encoding="utf-8"))):
                    if decision == "deny":
                        raise core.Rejected("human declined; call aborted")
                    return {"request_id": request_id, "principal": principal, "signature": f.read_text(encoding="utf-8")}
            await asyncio.sleep(POLL_SECONDS)
    finally:
        _cleanup(ws, request_id)
    if not shell_seen_since(ws, started):
        raise core.ConfirmationChannelUnreachable(
            f"confirmation channel not reachable: no signed human answer within the confirmation timeout ({timeout:g}s) and no "
            f"confirmation terminal was running; start it in a separate terminal with '{START_COMMAND}' and repeat the call; "
            "call aborted, nothing was changed")
    raise core.ConfirmationTimeout(f"no signed human answer within the confirmation timeout ({hint}); call aborted, nothing was changed")


# --- human CLI -----------------------------------------------------------------

def _load(ws, request_id):
    if not re.fullmatch(r"[0-9a-f]{16}", request_id):
        raise core.Rejected("invalid request id")
    f = pending_dir(ws) / f"{request_id}.json"
    if not f.exists():
        raise core.Rejected(f"no pending request {request_id}")
    req = json.loads(f.read_text(encoding="utf-8"))
    if req["expires"] < time.time():
        raise core.Rejected(f"request {request_id} expired")
    return req


def sign_decision(ws, request_id, decision, key):
    req = _load(ws, request_id)
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "payload"
        data.write_text(payload(request_id, req["message"], decision), encoding="utf-8")
        r = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(data)],
                           check=False)
        if r.returncode:
            raise core.Rejected("signing failed")
        sig = Path(f"{data}.sig").read_text(encoding="utf-8")
    (pending_dir(ws) / f"{request_id}.{decision}.sig").write_text(sig, encoding="utf-8")


def _default_key():
    r = subprocess.run(["git", "config", "user.signingkey"], capture_output=True, text=True, check=False, cwd=core.ROOT)
    return Path(r.stdout.strip()).expanduser() if r.stdout.strip() else None


def _open_requests(ws, skipped):
    """Unanswered, unexpired requests in arrival order, excluding ids the human skipped in this shell."""
    found = []
    for f in pending_dir(ws).glob("*.json"):
        req = json.loads(f.read_text(encoding="utf-8"))
        answered = any((pending_dir(ws) / f"{req['id']}.{d}.sig").exists() for d in ("approve", "deny"))
        if req["expires"] > time.time() and not answered and req["id"] not in skipped:
            found.append(req)
    return sorted(found, key=lambda r: r["created"])


def run_shell(ws, key, ask=input, sleep=time.sleep, out=print, poll=2.0, max_polls=None):
    """Interactive loop: show each new pending request and sign the human's decision. Never decides on its own."""
    skipped, shown, polls = set(), set(), 0
    out(f"Watching {pending_dir(ws)} for requests (every {poll:g}s). Ctrl-C (or 'q' if currently in shell interaction) quits.")
    while max_polls is None or polls < max_polls:
        polls += 1
        beat(ws)
        queue = _open_requests(ws, skipped)
        if not queue:
            sleep(poll)
            continue
        req = queue[0]
        if req["id"] not in shown:
            shown.add(req["id"])
            sys.stdout.write("\a")
        out(f"\nRequest {req['id']} ({len(queue)} open, {int(req['expires'] - time.time())}s left):\n  {req['message']}")
        beat(ws)
        answer = ask("[a]pprove  [d]eny  [s]kip  [q]uit > ").strip().lower()
        beat(ws)
        if answer in ("q", "quit"):
            return 0
        if answer in ("s", "skip", ""):
            skipped.add(req["id"])
        elif answer in ("a", "approve", "d", "deny"):
            decision = "approve" if answer[0] == "a" else "deny"
            try:
                sign_decision(ws, req["id"], decision, key)
                out(f"{decision} signed")
            except core.Rejected as e:
                out(f"not signed: {e}")
        else:
            out("unknown answer; request stays pending")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Human decision on a pending agent request")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list", help="list pending requests")
    sh = sub.add_parser("shell", help="interactive: watch for pending requests and decide on each (default in a terminal)")
    sh.add_argument("--key", type=Path, help="SSH private key (default: git config user.signingkey)")
    sh.add_argument("--poll", type=float, default=2.0, help="seconds between checks for new requests")
    for name in ("approve", "deny"):
        p = sub.add_parser(name, help=f"{name} one pending request by ID with a signed answer")
        p.add_argument("id")
        p.add_argument("--key", type=Path, help="SSH private key (default: git config user.signingkey)")
    argv = sys.argv[1:] if argv is None else argv
    a = ap.parse_args(argv)
    if a.cmd is None:
        a = ap.parse_args(["shell", *argv])
    ws = core.Workspace()
    try:
        if a.cmd == "list":
            for f in sorted(pending_dir(ws).glob("*.json")):
                req = json.loads(f.read_text(encoding="utf-8"))
                if req["expires"] >= time.time():
                    print(f"{req['id']}  {req['message']}")
            return 0
        if not sys.stdin.isatty():
            raise core.Rejected("run this command in an interactive terminal outside the agent session")
        if a.cmd == "shell":
            key = a.key or _default_key()
            if not key:
                raise core.Rejected("no signing key: pass --key or set git config user.signingkey")
            try:
                return run_shell(ws, key, poll=a.poll)
            except (KeyboardInterrupt, EOFError):
                print()
                return 0
        req = _load(ws, a.id)
        print(f"Request {req['id']}:\n  {req['message']}")
        key = a.key or _default_key()
        if not key:
            raise core.Rejected("no signing key: pass --key or set git config user.signingkey")
        sign_decision(ws, a.id, a.cmd, key)
        print(f"{a.cmd} signed")
        return 0
    except core.Rejected as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
