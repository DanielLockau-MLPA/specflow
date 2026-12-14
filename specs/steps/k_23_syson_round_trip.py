# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 23: SysON round trip. SysON is replaced by a local fake HTTP server; scenarios use no external network."""
import contextlib
import io
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from behave import given, then, when

import syson_normalize

MODEL = """package P {
    requirement <'SR-001'> A {
        doc /* The system shall work. */
    }
}
"""
SYSON_TEXT = "package P {\n\trequirement <'SR-001'> A {\n\t\tdoc /* I deleted the text. */\n\t}\n}\n"
MUTATIONS = ["createProject", "deleteProject", "uploadDocument"]


class FakeSyson(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.endswith("/documents/doc1"):
            data = self.server.document.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(data)
        elif self.path.endswith("/roots"):
            self._json([{"@id": "r1", "name": "SpecflowViews"}])
        elif self.path.endswith("/elements/r1"):
            self._json({"ownedMember": [{"@id": "v1"}]})
        elif self.path.endswith("/elements/v1"):
            self._json({"@type": "ViewUsage", "name": "needsTable"})
        else:
            self._json([])

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        state = self.server
        if self.path == "/api/graphql/upload":
            state.uploads.append(body)
            return self._json({"data": {"uploadDocument": {"__typename": "UploadDocumentSuccessPayload", "report": ""}}})
        query = json.loads(body)["query"]
        editing = lambda payload: self._json({"data": {"viewer": {"editingContext": payload}}})
        if "__schema" in query:
            return self._json({"data": {"__schema": {"mutationType": {"fields": [{"name": n} for n in state.mutations]}}}})
        if "projects(first" in query:
            edges = [{"node": {"id": "p1", "name": n, "currentEditingContext": {"id": "ec1"}}} for n in state.projects]
            return self._json({"data": {"viewer": {"projects": {"edges": edges}}}})
        if "createProject" in query:
            return self._json({"data": {"createProject": {"project": {"id": "p2", "currentEditingContext": {"id": "ec2"}}}}})
        if "deleteProject" in query:
            state.deleted += 1
            return self._json({"data": {"deleteProject": {"__typename": "SuccessPayload"}}})
        if "createRepresentation" in query:
            state.diagrams.append((json.loads(body)["variables"]["i"]["representationName"], json.loads(body)["variables"]["i"]["representationDescriptionId"]))
            return self._json({"data": {"createRepresentation": {"__typename": "CreateRepresentationSuccessPayload"}}})
        if "representationDescriptions" in query:
            return editing({"representationDescriptions": {"edges": [{"node": {"id": "rd1", "label": "General View"}},
                                                                      {"node": {"id": "rd2", "label": "Requirements Table View"}}]}})
        if "explorerDescriptions" in query:
            return editing({"explorerDescriptions": [{"id": "d"}]})
        if "treePath" in query:
            return editing({"treePath": {"treeItemIdsToExpand": ["element", "doc1"]}})
        return editing({"object": {"label": "a.sysml"} if "label" in query else {"id": "element"}})


def _server(context, projects=(), mutations=MUTATIONS, document=SYSON_TEXT):
    httpd = HTTPServer(("127.0.0.1", 0), FakeSyson)
    httpd.projects, httpd.mutations, httpd.document, httpd.uploads, httpd.deleted = list(projects), mutations, document, [], 0
    httpd.diagrams = []
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    previous = {k: os.environ.get(k) for k in ("SPECFLOW_SYSON_URL", "SPECFLOW_SYSON_PROJECT")}
    os.environ["SPECFLOW_SYSON_URL"] = f"http://127.0.0.1:{httpd.server_port}"
    os.environ["SPECFLOW_SYSON_PROJECT"] = "specflow-model"

    def restore():
        httpd.shutdown()
        httpd.server_close()
        for k, v in previous.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    context.add_cleanup(restore)
    context.syson = httpd


def _run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = syson_normalize.main(list(args))
    return code, out.getvalue(), err.getvalue()


@given("a SysON server that offers the upload and project mutations")
def full_server(context):
    _server(context)


@given("a SysON server without the upload mutation")
def server_without_upload(context):
    _server(context, mutations=["createProject", "deleteProject"])


@given("no SysON server is running")
def no_server(context):
    previous = os.environ.get("SPECFLOW_SYSON_URL")
    os.environ["SPECFLOW_SYSON_URL"] = "http://127.0.0.1:1"
    context.add_cleanup(lambda: os.environ.pop("SPECFLOW_SYSON_URL", None) if previous is None
                        else os.environ.__setitem__("SPECFLOW_SYSON_URL", previous))
    context.syson = None


@given("a SysON server without the project")
def server_without_project(context):
    _server(context)


@given("a SysON server that already has the project")
def server_with_project(context):
    _server(context, projects=["specflow-model"])


@given("a SysON server that holds the project with a changed documentation text")
def server_with_changed_doc(context):
    _server(context, projects=["specflow-model"])


@given("a model with a needs file and a use case file")
def prefixed_files(context):
    context.root = Path(tempfile.mkdtemp(prefix="specflow-syson-rt-"))
    (context.root / "model").mkdir()
    for name in ("00_needs.sysml", "10_use_cases.sysml"):
        (context.root / "model" / name).write_text(MODEL, encoding="utf-8")


@given("a model with two files")
def two_files(context):
    context.root = Path(tempfile.mkdtemp(prefix="specflow-syson-rt-"))
    (context.root / "model").mkdir()
    for name in ("a.sysml", "b.sysml"):
        (context.root / "model" / name).write_text(MODEL, encoding="utf-8")


@when("the SysON capability check is run")
def run_check(context):
    context.code, context.output, context.errors = _run("check")


@when("model files are pushed to SysON")
def push(context):
    context.code, context.output, context.errors = _run("push", "--root", str(context.root))


@when("model files are pushed to SysON without default views")
def push_without_views(context):
    context.code, context.output, context.errors = _run("push", "--no-views", "--root", str(context.root))


@when("model files are pushed to SysON with the replace option")
def push_replace(context):
    context.code, context.output, context.errors = _run("push", "--replace", "--root", str(context.root))


@when("the project is pulled from SysON into a scratch directory")
def pull_scratch(context):
    context.scratch = context.root / ".specflow" / "syson"
    context.code, context.output, context.errors = _run("pull", "--root", str(context.root), "--out", str(context.scratch))


@when("the project is pulled from SysON into the model directory")
def pull_model(context):
    try:
        _run("pull", "--root", str(context.root), "--out", "model")
        context.error = None
    except SystemExit as e:
        context.error = str(e)


@when("the difference report is requested for the scratch directory")
def diff_scratch(context):
    context.code, context.output, _ = _run("diff", str(context.scratch), "--root", str(context.root), "--json")
    context.report = json.loads(context.output)["a.sysml"]


@then("the capability check succeeds")
def check_ok(context):
    assert context.code == 0 and "FAIL" not in context.output, context.output


@then("the capability check fails and names the missing mutation")
def check_fails(context):
    assert context.code == 1 and "uploadDocument" in context.output, context.output


@then("the command reports that SysON is not reachable")
def not_reachable(context):
    assert context.code == 2 and "not reachable" in context.errors, context.errors


@then("both model files were uploaded to SysON")
def both_uploaded(context):
    assert context.code == 0, context.errors
    uploads = [u for u in context.syson.uploads if b"SpecflowViews" not in u]
    assert len(uploads) == 2
    assert all(b"The system shall work" in upload for upload in uploads)
    assert "a.sysml" in context.output and "b.sysml" in context.output


@then("a generated view file exposing the model elements was uploaded last and a table view got a requirements table")
def views_created(context):
    assert context.code == 0, context.errors
    assert len(context.syson.uploads) == 3
    assert b"expose P::**" in context.syson.uploads[-1] and b"expose P::A" in context.syson.uploads[-1]
    assert b"needsTable" in context.syson.uploads[-1] and b"needsToSystemRequirementsDiagram" in context.syson.uploads[-1]
    assert context.syson.diagrams == [("needsTable", "rd2")] and "created diagram needsTable" in context.output


@then("only the model files were uploaded and no diagram was created")
def no_views_created(context):
    assert context.code == 0, context.errors
    assert len(context.syson.uploads) == 2 and context.syson.diagrams == []


@then("the command refuses and mentions the replace option")
def refuses_replace(context):
    assert context.code == 2 and "--replace" in context.errors, context.errors


@then("nothing was uploaded to SysON")
def nothing_uploaded(context):
    assert context.syson.uploads == [] and context.syson.deleted == 0


@then("the old project was deleted and both model files were uploaded to SysON")
def replaced(context):
    assert context.code == 0, context.errors
    assert context.syson.deleted == 1 and len([u for u in context.syson.uploads if b"SpecflowViews" not in u]) == 2


@then("the report lists the changed documentation text")
def changed_doc(context):
    assert context.code == 1, context.output
    assert any("The system shall work" in item for item in context.report["removed"]), context.report
    assert any("I deleted the text" in item for item in context.report["added"]), context.report


@then("the model files are unchanged")
def model_unchanged(context):
    for name in ("a.sysml", "b.sysml"):
        assert (context.root / "model" / name).read_text(encoding="utf-8") == MODEL


@then("the pull refuses because the path is gated")
def pull_refused(context):
    assert context.error and "gated path" in context.error, context.error
    assert not (context.root / "model" / "a.sysml.pulled").exists()
    assert (context.root / "model" / "a.sysml").read_text(encoding="utf-8") == MODEL
