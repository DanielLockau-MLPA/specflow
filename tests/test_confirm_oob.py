# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import asyncio
import functools
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import confirm_oob
import specflow_core as core


def aio(fn):
    @functools.wraps(fn)
    def run(*a, **k):
        return asyncio.run(fn(*a, **k))
    return run


def keygen(directory, name):
    key = directory / name
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True, capture_output=True)
    return key


@pytest.fixture
def ws(tmp_path, monkeypatch):
    root = tmp_path / "ws"
    (root / "approvals/keys").mkdir(parents=True)
    key = keygen(tmp_path, "human")
    (root / "approvals/keys/human.pub").write_text((tmp_path / "human.pub").read_text())
    (root / "approvals/roles.json").write_text(json.dumps({"human": ["reviewer"]}))
    monkeypatch.setattr(core, "ROOT", root.resolve())
    w = core.Workspace()
    w.key = key
    w.stranger = keygen(tmp_path, "stranger")
    return w


class NoElicit:
    async def elicit(self, *a, **k):
        raise RuntimeError("client cannot elicit")


async def pending_id(ws):
    for _ in range(50):
        files = list(confirm_oob.pending_dir(ws).glob("*.json"))
        if files:
            return files[0].stem
        await asyncio.sleep(0.05)
    raise AssertionError("no pending request")


async def decide(ws, decision, key, message="Commit x"):
    task = asyncio.create_task(confirm_oob.confirm(None, message, 2, ws))
    request_id = await pending_id(ws)
    confirm_oob.sign_decision(ws, request_id, decision, key)
    return task


@aio
async def test_signed_approval_lets_the_call_proceed(ws):
    await (await decide(ws, "approve", ws.key))
    assert not list(confirm_oob.pending_dir(ws).glob("*"))


@aio
async def test_signed_denial_aborts(ws):
    with pytest.raises(core.Rejected, match="declined"):
        await (await decide(ws, "deny", ws.key))


@aio
async def test_signature_of_a_key_without_role_is_ignored(ws):
    with pytest.raises(core.Rejected, match="no signed human answer"):
        await (await decide(ws, "approve", ws.stranger))


@aio
async def test_signature_is_bound_to_request_and_message(ws):
    task = asyncio.create_task(confirm_oob.confirm(None, "Commit x", 1, ws))
    request_id = await pending_id(ws)
    confirm_oob.sign_decision(ws, request_id, "approve", ws.key)
    sig = (confirm_oob.pending_dir(ws) / f"{request_id}.approve.sig").read_text()
    assert confirm_oob.verify(ws, request_id, "Commit x", "approve", sig) == "human"
    assert confirm_oob.verify(ws, request_id, "Commit y", "approve", sig) is None
    assert confirm_oob.verify(ws, "0" * 16, "Commit x", "approve", sig) is None
    assert confirm_oob.verify(ws, request_id, "Commit x", "deny", sig) is None
    await task


@aio
async def test_auto_mode_falls_back_when_the_client_cannot_elicit(ws, monkeypatch):
    monkeypatch.setenv("SPECFLOW_CONFIRM_MODE", "auto")
    monkeypatch.setenv("SPECFLOW_CONFIRM_TIMEOUT", "2")
    task = asyncio.create_task(core.confirm(NoElicit(), "Commit x"))
    request_id = await pending_id(ws)
    confirm_oob.sign_decision(ws, request_id, "approve", ws.key)
    await task


@aio
async def test_default_mode_stays_closed_without_a_channel(ws):
    with pytest.raises(core.Rejected, match="no confirmation channel"):
        await core.confirm(NoElicit(), "Commit x")
    assert not list(confirm_oob.pending_dir(ws).glob("*"))


@aio
async def test_invalid_mode_is_refused(ws, monkeypatch):
    monkeypatch.setenv("SPECFLOW_CONFIRM_MODE", "tty")
    with pytest.raises(core.Rejected, match="invalid SPECFLOW_CONFIRM_MODE"):
        await core.confirm(NoElicit(), "Commit x")


def test_shell_signs_each_request_and_skip_leaves_it_pending(ws):
    first = confirm_oob.create_request(ws, "Commit a", 60)
    second = confirm_oob.create_request(ws, "Commit b", 60)
    third = confirm_oob.create_request(ws, "Commit c", 60)
    answers = iter(["a", "s", "d", "q"])
    shown = []
    confirm_oob.run_shell(ws, ws.key, ask=lambda _p: next(answers), sleep=lambda _s: None, out=shown.append, max_polls=10)
    d = confirm_oob.pending_dir(ws)
    assert confirm_oob.verify(ws, first, "Commit a", "approve", (d / f"{first}.approve.sig").read_text())
    assert confirm_oob.verify(ws, third, "Commit c", "deny", (d / f"{third}.deny.sig").read_text())
    assert not list(d.glob(f"{second}.*.sig"))
    assert any("Commit b" in str(s) for s in shown)


def test_shell_waits_without_deciding_and_ignores_expired(ws):
    confirm_oob.create_request(ws, "Commit old", -1)
    sleeps = []
    confirm_oob.run_shell(ws, ws.key, ask=lambda _p: pytest.fail("asked about nothing"), sleep=sleeps.append, out=lambda *_: None, max_polls=3)
    assert len(sleeps) == 3 and not list(confirm_oob.pending_dir(ws).glob("*.sig"))


@aio
async def test_timeout_without_a_running_shell_names_the_missing_channel(ws):
    with pytest.raises(core.ConfirmationChannelUnreachable, match="not reachable.*tools/confirm_oob.py"):
        await confirm_oob.confirm(None, "Commit x", 0.2, ws)


@aio
async def test_timeout_with_a_running_shell_is_a_plain_timeout(ws):
    confirm_oob.beat(ws)
    with pytest.raises(core.ConfirmationTimeout) as e:
        await confirm_oob.confirm(None, "Commit x", 0.2, ws)
    assert not isinstance(e.value, core.ConfirmationChannelUnreachable)


FIELDS = ("model", "review", ["human"], "Q?", "Do it.", "Because.", [])


async def signed_entry(ws, decision="Do it."):
    stage, kind, participants, question, _d, rationale, affected = FIELDS
    on = "HEAD@abc123"
    message = core.confirmation_message(stage, kind, participants, question, decision, rationale, affected, [], "decided", on)
    task = asyncio.create_task(confirm_oob.confirm(None, message, 2, ws))
    request_id = await pending_id(ws)
    confirm_oob.sign_decision(ws, request_id, "approve", ws.key)
    record = await task
    return core.record_decision(stage, kind, participants, question, decision, rationale, affected, ws,
                                confirmation=record, on=on, request_key=f"k-{decision}")


@aio
async def test_signed_decision_verifies_and_tampering_is_detected(ws):
    core.record_decision(*FIELDS[:2], ["human"], "old?", "old", "old", [], ws)
    eid = await signed_entry(ws)
    report = core.verify_decisions(ws)
    assert report["ok"] and (report["legacy"], report["signed"]) == (1, 1), report
    assert "- confirmed-by: human\n" in (ws.root / "decisions/model.md").read_text()
    log = ws.root / "decisions/model.md"
    log.write_text(log.read_text().replace("- decision: Do it.", "- decision: Do something else."))
    report = core.verify_decisions(ws)
    assert not report["ok"] and report["problems"][0].startswith(f"{eid} (model): invalid")


@aio
async def test_unsigned_entry_after_the_first_signed_one_is_a_problem(ws):
    await signed_entry(ws)
    core.record_decision(*FIELDS[:2], ["human"], "later?", "later", "later", [], ws)
    report = core.verify_decisions(ws)
    assert not report["ok"] and "DL-002 (model): unsigned" in report["problems"][0]


def git_in(ws, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=ws.root, check=True,
                   capture_output=True)


@aio
async def test_entry_survives_key_removal_and_rotation_but_not_an_unknown_fingerprint(ws, tmp_path):
    git_in(ws, "init", "-q", "-b", "main")
    git_in(ws, "add", "-A")
    git_in(ws, "commit", "-q", "-m", "keys")
    await signed_entry(ws)
    git_in(ws, "rm", "-q", "approvals/keys/human.pub")
    git_in(ws, "commit", "-q", "-m", "key removed")
    assert core.verify_decisions(ws)["ok"]

    (ws.root / "approvals/keys").mkdir(exist_ok=True)
    (ws.root / "approvals/keys/human.pub").write_text((tmp_path / "stranger.pub").read_text())
    git_in(ws, "add", "-A")
    git_in(ws, "commit", "-q", "-m", "key replaced")
    assert core.verify_decisions(ws)["ok"]

    log = ws.root / "decisions/model.md"
    log.write_text(log.read_text().replace("- confirmed-key: SHA256:", "- confirmed-key: SHA256:bogus", 1))
    report = core.verify_decisions(ws)
    assert not report["ok"] and "was ever registered" in report["problems"][0]

