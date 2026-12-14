# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import syson_client as sc
import syson_normalize as sn


class FakeSyson(BaseHTTPRequestHandler):
    projects: ClassVar[dict] = {}
    uploads: ClassVar[list] = []

    def log_message(self, *args):
        pass

    def _send(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send([])

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/api/graphql/upload":
            FakeSyson.uploads.append(body)
            return self._send({"data": {"uploadDocument": {"__typename": "UploadDocumentSuccessPayload", "report": ""}}})
        query = json.loads(body)["query"]
        if "__schema" in query:
            names = ["createProject", "deleteProject", "uploadDocument"][: self.server.capabilities]
            return self._send({"data": {"__schema": {"mutationType": {"fields": [{"name": n} for n in names]}}}})
        if "projects(first" in query:
            edges = [{"node": {"id": "p1", "name": n, "currentEditingContext": {"id": "ec1"}}} for n in FakeSyson.projects]
            return self._send({"data": {"viewer": {"projects": {"edges": edges}}}})
        if "createProject" in query:
            FakeSyson.projects["created"] = True
            return self._send({"data": {"createProject": {"project": {"id": "p2", "currentEditingContext": {"id": "ec2"}}}}})
        return self._send({"data": {"deleteProject": {"__typename": "SuccessPayload"}}})


@pytest.fixture
def server():
    FakeSyson.projects, FakeSyson.uploads = {}, []
    httpd = HTTPServer(("127.0.0.1", 0), FakeSyson)
    httpd.capabilities = 3
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd, f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_check_reports_missing_capability_and_unreachable_server(server):
    httpd, base = server
    assert all(level == "ok" for level, _ in sc.check(base))
    httpd.capabilities = 2
    assert [level for level, _ in sc.check(base)] == ["ok", "fail"]
    assert sc.check("http://127.0.0.1:1")[0][0] == "fail"


def test_push_uploads_every_model_file_and_refuses_to_replace_without_flag(server, tmp_path):
    _, base = server
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "a.sysml").write_text("package A {}")
    (tmp_path / "model" / "b.sysml").write_text("package B {}")
    assert set(sc.push(tmp_path, base, "m")[0]) == {"a.sysml", "b.sysml"}
    assert len(FakeSyson.uploads) == 2 and b'"map"' in FakeSyson.uploads[0] and b"package A" in FakeSyson.uploads[0]
    FakeSyson.projects["m"] = True
    with pytest.raises(sc.SysonError, match="--replace"):
        sc.push(tmp_path, base, "m")
    assert sc.push(tmp_path, base, "m", replace=True)


def test_pull_never_writes_into_gated_paths(tmp_path):
    with pytest.raises(SystemExit):
        sn._check_out(tmp_path / "model" / "x", tmp_path)
    with pytest.raises(SystemExit):
        sn.main(["pull", "--root", str(tmp_path), "--out", "specs/features"])


def test_default_views_expose_elements_by_id_and_tables_by_package(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "00_needs.sysml").write_text(
        "package Needs {\n part <'STK-001'> Owner : Stakeholder;\n requirement <'N-001'> First : Need { doc /* x */ }\n}")
    (tmp_path / "model" / "20_req.sysml").write_text("package Reqs {\n requirement <'SR-001'> Sys : SystemRequirement { }\n}")
    (tmp_path / "model" / "05_src.sysml").write_text("package Src {\n item <'SRC-001'> Brief : RequirementSource { }\n}")
    text = sc.views_text(tmp_path)
    assert "view stakeholderSourceNeedsDiagram" in text and "expose Needs::Owner;" in text and "expose Needs::First;" in text
    assert "view needsTable" in text and "expose Needs::**;" in text and "expose Reqs::**;" in text
    assert "view needsToSystemRequirementsDiagram" in text and "expose Reqs::Sys;" in text
    assert "designRequirementsTable" not in text and "useCaseCoverageDiagram" not in text
    assert sc.views_text(tmp_path / "missing") == ""
