# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 20: decision signatures across key removal and rotation (WR-018)."""
import shutil

from behave import then, when

import specflow_core as core


def commit_keys(w, message):
    w.git("add", "-A", "approvals")
    w.git("commit", "-q", "--allow-empty", "-m", message)


@when("the signer's public key is removed from the registered keys")
def remove_key(context):
    w = context.world
    w.git("rm", "-q", "approvals/keys/alice.pub")
    commit_keys(w, "remove key")


@when("the signer's public key is replaced by a different key")
def rotate_key(context):
    w = context.world
    shutil.copy(w.keys.public("mallory"), w.root / "approvals/keys/alice.pub")
    commit_keys(w, "rotate key")


@when("the signed entry names a key fingerprint that was never registered")
def bogus_fingerprint(context):
    log = context.world.root / "decisions/model.md"
    log.write_text(log.read_text(encoding="utf-8").replace("- confirmed-key: SHA256:", "- confirmed-key: SHA256:bogus", 1),
                   encoding="utf-8")


@then("the decision verification reports the entry as signed without problems")
def signed_without_problems(context):
    report = core.verify_decisions(context.world.ws)
    assert report["ok"] and report["signed"] == 1, report
