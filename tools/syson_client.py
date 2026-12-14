# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Optional SysON round trip for human review (WR-020, WR-023, DR-047). Standard library only, no agent, no model writes.

  uv run python tools/specflow.py syson check
  uv run python tools/specflow.py syson push [--replace]     upload model/*.sysml into a SysON project
  uv run python tools/specflow.py syson pull [--out DIR]     download the project as SysML text (default .specflow/syson)

SysON base URL and project name come from SPECFLOW_SYSON_URL (default http://localhost:8080) and SPECFLOW_SYSON_PROJECT
(default specflow-model). The REST API answers reads only; writes use SysON's GraphQL API. SysON has no version endpoint, so
`check` verifies the capabilities used instead. `pull` writes into a scratch directory and never into a gated path; what it
brings back is untrusted input that reaches the model only through `syson diff` and a `model-mcp` proposal (confirmed out of band).
"""
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)

DEFAULT_URL = "http://localhost:8080"
DEFAULT_PROJECT = "specflow-model"
TEMPLATE = "sysmlv2-template"
# the document SysON creates with every new project; it holds no model content
TEMPLATE_STUB = "package Package1 { view view1 : StandardViewDefinitions::GeneralView; }"
NEEDED_MUTATIONS = {"createProject", "deleteProject", "uploadDocument"}


VIEWS_FILE = "specflow_views.sysml"
VIEWS_PACKAGE = "SpecflowViews"
# default view set: (view name, representation, exposed elements). SysON draws an exposed package as a single box and ignores
# `filter`, so connectivity views expose the elements of the given ID prefixes one by one (the dependencies between them become
# edges), and table views expose a whole package recursively (`::**`, a table lists the requirements below it).
# Entries of the third field: an ID prefix ("STK"), or a model file prefix ("20_") for the package of that file.
DIAGRAM, TABLE = "General View", "Requirements Table View"
DEFAULT_VIEWS = (("stakeholderSourceNeedsDiagram", DIAGRAM, ("STK", "SRC", "N")),
                 ("needsTable", TABLE, ("00_",)),
                 ("useCaseCoverageDiagram", DIAGRAM, ("UC", "N")),
                 ("needsToSystemRequirementsDiagram", DIAGRAM, ("N", "SR")),
                 ("systemRequirementsTable", TABLE, ("20_",)),
                 ("systemToDesignRequirementsDiagram", DIAGRAM, ("SR", "DR")),
                 ("designRequirementsTable", TABLE, ("30_",)))
ELEMENT = re.compile(r"^\s*(?:part|item|requirement|use case)\s+<'([A-Z]+)-\d+'>\s+(\w+)", re.MULTILINE)


class SysonError(RuntimeError):
    pass


def settings():
    """(base URL, project name) from the environment."""
    return os.environ.get("SPECFLOW_SYSON_URL", DEFAULT_URL).rstrip("/"), os.environ.get("SPECFLOW_SYSON_PROJECT", DEFAULT_PROJECT)


def _open(request):
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as e:
        raise SysonError(f"SysON answered {e.code} for {request.full_url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise SysonError(f"SysON is not reachable at {request.full_url}: {getattr(e, 'reason', e)}") from e


def graphql(base, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    reply = json.loads(_open(urllib.request.Request(f"{base}/api/graphql", body, {"Content-Type": "application/json"})))
    if reply.get("errors"):
        raise SysonError("SysON GraphQL error: " + "; ".join(e.get("message", "?") for e in reply["errors"])[:300])
    return reply["data"]


def upload_document(base, editing_context, path):
    """Upload one SysML file; returns SysON's conversion report (warnings, for example unresolved imports)."""
    query = ("mutation($input:UploadDocumentInput!){ uploadDocument(input:$input){ __typename "
             "... on UploadDocumentSuccessPayload { report } ... on ErrorPayload { messages { body } } } }")
    operations = {"query": query, "variables": {"input": {"id": str(uuid.uuid4()), "editingContextId": editing_context,
                                                          "file": None, "readOnly": False}}}
    boundary = uuid.uuid4().hex
    parts = [("operations", None, json.dumps(operations).encode()), ("map", None, b'{"0":"variables.file"}'),
             ("0", Path(path).name, Path(path).read_bytes())]
    body = b"".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"'.encode() + (f'; filename="{f}"'.encode() if f else b"")
        + b"\r\n\r\n" + data + b"\r\n" for n, f, data in parts) + f"--{boundary}--\r\n".encode()
    reply = json.loads(_open(urllib.request.Request(
        f"{base}/api/graphql/upload", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})))
    payload = (reply.get("data") or {}).get("uploadDocument") or {}
    if payload.get("__typename") != "UploadDocumentSuccessPayload":
        raise SysonError(f"upload of {Path(path).name} failed: {json.dumps(reply)[:300]}")
    return payload.get("report", "")


def views_text(root):
    """SysML text of the default view set, generated from the packages and element IDs in model/ (a view is left out when any of its parts has no elements)."""
    packages, elements = {}, {}
    for f in sorted((Path(root) / "model").glob("*.sysml")):
        text = f.read_text(encoding="utf-8")
        found = re.search(r"^package\s+(\w+)", text, re.MULTILINE)
        if found:
            packages[f.name] = found.group(1)
            for prefix, name in ELEMENT.findall(text):
                elements.setdefault(prefix, []).append(f"{found.group(1)}::{name}")
    views = []
    for name, _, exposed in DEFAULT_VIEWS:
        lines, complete = [], True
        for entry in exposed:
            found = ([f"{pkg}::**" for file, pkg in packages.items() if file.startswith(entry)] if entry[0].isdigit()
                     else elements.get(entry, []))
            lines += found
            complete = complete and bool(found)
        if lines and complete:
            views.append(f"    view {name} : StandardViewDefinitions::GeneralView {{\n"
                         + "".join(f"        expose {line};\n" for line in lines) + "    }\n")
    return f"package {VIEWS_PACKAGE} {{\n" + "".join(views) + "}\n" if views else ""


def _rest(base, project, path):
    return json.loads(_open(urllib.request.Request(f"{base}/api/rest/projects/{project['id']}/commits/{project['id']}/{path}")))


def create_views(base, project):
    """Create a diagram for every view of the generated view package; returns the view names. SysON does not create diagrams from imported view statements."""
    root = next((r for r in _rest(base, project, "roots") if r.get("name") == VIEWS_PACKAGE), None)
    if not root:
        return []
    ec, created = project["editing_context"], []
    for member in _rest(base, project, f"elements/{root['@id']}").get("ownedMember", []):
        element = _rest(base, project, f"elements/{member['@id']}")
        if element.get("@type") != "ViewUsage":
            continue
        wanted_label = TABLE if element.get("name", "").endswith("Table") else DIAGRAM
        object_id = graphql(base, "query($e:ID!,$o:ID!){ viewer { editingContext(editingContextId:$e) { object(objectId:$o) { id } } } }",
                            {"e": ec, "o": member["@id"]})["viewer"]["editingContext"]["object"]["id"]
        descriptions = graphql(base, "query($e:ID!,$o:ID!){ viewer { editingContext(editingContextId:$e) { representationDescriptions(objectId:$o) "
                                     "{ edges { node { id label } } } } } }",
                               {"e": ec, "o": object_id})["viewer"]["editingContext"]["representationDescriptions"]["edges"]
        wanted = next((e["node"]["id"] for e in descriptions if e["node"]["label"] == wanted_label), None)
        if wanted:
            graphql(base, "mutation($i:CreateRepresentationInput!){ createRepresentation(input:$i){ __typename } }",
                    {"i": {"id": str(uuid.uuid4()), "editingContextId": ec, "objectId": object_id,
                           "representationDescriptionId": wanted, "representationName": element.get("name", wanted_label)}})
            created.append(element.get("name", wanted_label))
    return created


def check(base):
    """[(level, message)] for the capabilities the round trip needs; 'fail' when SysON cannot be used."""
    try:
        rest = json.loads(_open(urllib.request.Request(f"{base}/api/rest/projects")))
        mutations = {f["name"] for f in graphql(base, "{ __schema { mutationType { fields { name } } } }")
                     ["__schema"]["mutationType"]["fields"]}
    except (SysonError, ValueError) as e:
        return [("fail", str(e))]
    missing = sorted(NEEDED_MUTATIONS - mutations)
    return [("ok", f"REST API answers ({len(rest)} projects)"),
            ("fail", f"GraphQL mutations missing: {', '.join(missing)}") if missing else ("ok", "GraphQL upload and project mutations available")]


def find_project(base, name):
    """{'id', 'name', 'editing_context'} of the project with this name, or None."""
    data = graphql(base, "{ viewer { projects(first: 200) { edges { node { id name currentEditingContext { id } } } } } }")
    for edge in data["viewer"]["projects"]["edges"]:
        node = edge["node"]
        if node["name"] == name:
            return {"id": node["id"], "name": name, "editing_context": node["currentEditingContext"]["id"]}
    return None


def _create_project(base, name):
    data = graphql(base, "mutation($i:CreateProjectInput!){ createProject(input:$i){ __typename "
                         "... on CreateProjectSuccessPayload { project { id currentEditingContext { id } } } } }",
                   {"i": {"id": str(uuid.uuid4()), "name": name, "templateId": TEMPLATE, "libraryIds": []}})["createProject"]
    if "project" not in data:
        raise SysonError(f"SysON did not create the project {name}")
    return {"id": data["project"]["id"], "name": name, "editing_context": data["project"]["currentEditingContext"]["id"]}


def push(root, base, name, replace=False, views=True):
    """Upload model/*.sysml into the project (and, unless views is false, the generated default views as diagrams).

    Returns ({file name: conversion report}, [diagram names]). An existing project is only replaced on request."""
    files = sorted((Path(root) / "model").glob("*.sysml"))
    if not files:
        raise SysonError("no model/*.sysml to upload")
    existing = find_project(base, name)
    if existing and not replace:
        raise SysonError(f"project {name} exists in SysON; use --replace to delete and recreate it (its views are lost)")
    if existing:
        graphql(base, "mutation($i:DeleteProjectInput!){ deleteProject(input:$i){ __typename } }",
                {"i": {"id": str(uuid.uuid4()), "projectId": existing["id"]}})
    project = _create_project(base, name)
    reports = {f.name: upload_document(base, project["editing_context"], f) for f in files}
    text, diagrams = (views_text(root) if views else ""), []
    if text:
        # uploaded last so that the exposed packages resolve
        with tempfile.TemporaryDirectory() as tmp:
            generated = Path(tmp) / VIEWS_FILE
            generated.write_text(text, encoding="utf-8")
            reports[VIEWS_FILE] = upload_document(base, project["editing_context"], generated)
        diagrams = create_views(base, project)
    return reports, diagrams


def _documents(base, project):
    """{document id: file name} of the project, found through the explorer path of each root element."""
    description = graphql(base, "query($e:ID!){ viewer { editingContext(editingContextId:$e) { explorerDescriptions { id } } } }",
                          {"e": project["editing_context"]})["viewer"]["editingContext"]["explorerDescriptions"][0]["id"]
    tree = "explorer://?treeDescriptionId=" + urllib.parse.quote(description, safe="") + "&expandedIds=[]&activeFilterIds=[]"
    roots = json.loads(_open(urllib.request.Request(f"{base}/api/rest/projects/{project['id']}/commits/{project['id']}/roots")))
    found = {}
    for root in roots:
        node = graphql(base, "query($e:ID!,$o:ID!){ viewer { editingContext(editingContextId:$e) { object(objectId:$o) { id } } } }",
                       {"e": project["editing_context"], "o": root["@id"]})["viewer"]["editingContext"]["object"]
        path = graphql(base, "query($e:ID!,$t:ID!,$s:[ID!]!){ viewer { editingContext(editingContextId:$e) "
                             "{ treePath(treeId:$t, selectionEntryIds:$s) { treeItemIdsToExpand } } } }",
                       {"e": project["editing_context"], "t": tree, "s": [node["id"]]})["viewer"]["editingContext"]["treePath"]
        document = path["treeItemIdsToExpand"][-1]
        if document not in found:
            label = graphql(base, "query($e:ID!,$o:ID!){ viewer { editingContext(editingContextId:$e) { object(objectId:$o) { label } } } }",
                            {"e": project["editing_context"], "o": document})["viewer"]["editingContext"]["object"]["label"]
            found[document] = label
    return found


def pull(base, name, out):
    """Download the project's documents as SysML text into `out`; returns the file names written."""
    project = find_project(base, name)
    if not project:
        raise SysonError(f"project {name} not found in SysON")
    Path(out).mkdir(parents=True, exist_ok=True)
    written = []
    for document, label in sorted(_documents(base, project).items(), key=lambda kv: kv[1]):
        # SysON negotiates on Accept: text/html returns the SysML text, application/json the element tree
        text = _open(urllib.request.Request(f"{base}/api/editingcontexts/{project['editing_context']}/documents/{document}",
                                            headers={"Accept": "text/html"}))
        if " ".join(text.decode("utf-8", "replace").split()) == TEMPLATE_STUB or f"package {VIEWS_PACKAGE}" in text.decode("utf-8", "replace"):
            continue
        target = Path(out) / Path(label).name
        target.write_bytes(text)
        written.append(target.name)
    return written
