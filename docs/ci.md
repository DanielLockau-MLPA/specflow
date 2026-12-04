# CI merge gate (GitHub)

`.github/workflows/ci.yml` is a thin wrapper around `tools/ci.py`; everything it does can be run locally.

| Job | Runs on | Steps |
| --- | --- | --- |
| `verify` | every pull request | `ruff`, `pytest`, `specflow validate`, `specflow trace`, fresh `specflow run` (the committed `last_run.json` is not trusted) |
| `gates` | pull requests into `main` | `specflow gate G1`..`G4` (G4 with `--run`) |

```
uv run python tools/ci.py verify
uv run python tools/ci.py gates --base origin/main
uv run python tools/ci.py plan --target main     # prints: verify gates
```

`specflow validate` runs with the OMG Pilot Implementation (`--pilot`). `tools/ci.py` downloads the pinned kernel on first use (`tools/pilot.py install`, SHA-256 checked) and needs a JDK on the runner (the GitHub ubuntu images have one). Gates with `"pilot": true` fail closed when the Pilot is missing.

## Trust anchor
`gates` sets `SPECFLOW_TRUST_REF` to the PR base commit. `approvals/keys/`, `approvals/roles.json` and
`approvals/gates.json` are then read from that commit, so a pull request cannot add its own key, role or weaker gate.
Changing the anchor is itself a normal reviewed change: it takes effect for the next pull request.
The workflow uses `pull_request` (never `pull_request_target`), `contents: read`, and SHA-pinned actions.

## Merge commits
Approvals are signed tags on a commit, checked by scope content, not by SHA. A merge commit that leaves the scope
unchanged keeps all gates open (covered by `tests/test_ci.py`). Allow only merge commits; squash and rebase merges
rewrite history and are disabled.

## One-time GitHub setup (not expressible in the repository)
1. **Branch ruleset for `main`**: require a pull request, require status checks `verify` and `gates`, require code
   owner review, block force pushes and deletion, allow merge method *Merge* only.
2. **Tag ruleset for `approval/*` and `waiver/*`**: restrict creation to the approvers, block update and delete, give
   no bypass to automation or agent identities. This replaces `tools/hooks/pre-receive`, which cannot run on github.com;
   CI re-verifies every signature against the base-branch keys.
3. Keep `.github/CODEOWNERS` owners in sync with real maintainers.

Not included: diagram rendering and the Java cross-check (too heavy for CI); Azure DevOps pipeline.
