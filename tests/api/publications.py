# tests/api/publications.py
#
# Helpers for the publication API tests (DataSpace#243). Publication mutations
# always return HTTP 200 and report failure in `success` / `errors`, so the
# helpers return the mutation payload and leave the asserting to the tests.

import json
import time
import uuid

import pytest
import requests

from tests.api.client import GATEWAY_STATUSES

RESULT = "success errors { fieldErrors { field messages } nonFieldErrors }"
PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj "
    b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
)


def gql(client, query, variables=None, org=None):
    """POST a query and return the whole body, top-level `errors` included.

    `org` sends the `organization` header for this request only, so the shared
    session client is left untouched.
    """
    headers = {"organization": _org_slug_for_header(client, org)} if org else {}
    post = lambda: client.session.post(
        client.endpoint, json={"query": query, "variables": variables or {}}, headers=headers, timeout=60,
    )
    is_mutation = query.lstrip().startswith("mutation")
    if is_mutation:
        # A kept-alive connection may already be closed by the server, and a mutation
        # that fails on it cannot be sent again safely. Start it on a fresh one.
        client.session.close()
    try:
        resp = post()
    except requests.ConnectionError:
        # dev's nginx closes connections idle for 65s, so after a long browser step
        # every pooled connection can be dead. Drop the whole pool, then retry
        # reads once on a fresh connection; never mutations, which might have applied.
        if is_mutation:
            raise
        client.session.close()
        resp = post()
    # An overloaded dev answers 502/503/504. Reads are safe to send again.
    for _ in range(2):
        if is_mutation or resp.status_code not in GATEWAY_STATUSES:
            break
        time.sleep(3)
        resp = post()
    resp.raise_for_status()
    return resp.json()


_SLUGS = {}  # (endpoint, name or slug) -> slug


def _org_slug_for_header(client, org):
    """The `organization` header takes a slug. Callers often hold the display
    name (`writable_org`), and dev answers a name with a 500 (ValueError)."""
    key = (client.endpoint, org)
    if key not in _SLUGS:
        orgs = (gql(client, "{ organizations { name slug } }").get("data") or {}).get("organizations") or []
        _SLUGS[key] = next((o["slug"] for o in orgs if org in (o["name"], o["slug"])), org)
    return _SLUGS[key]


def mutate(client, name, query, variables=None, org=None):
    """Run a publication mutation and return its payload ({success, errors, data})."""
    body = gql(client, query, variables, org)
    assert "errors" not in body, f"{name}: GraphQL errors {body['errors']}"
    return body["data"][name]


def unique_title(prefix="api test"):
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def create(client, org=None, **fields):
    """Create a draft and return its data. List fields default to empty.

    DataSpaceBackend#384 removed `authors` from CreatePublicationInput: sending
    it, even `[]`, now fails GraphQL validation before the mutation runs. Do
    not add it back here — pass contributorIds explicitly if a caller needs one.
    """
    fields = {"sectorIds": [], "geographyIds": [], **fields}
    payload = mutate(
        client, "createPublication",
        "mutation($i: CreatePublicationInput!){ createPublication(input:$i){ %s "
        "data { id title slug status license authors description isIndividualPublication "
        "organization { name } } } }" % RESULT,
        {"i": fields}, org,
    )
    assert payload["success"], f"createPublication failed: {payload['errors']}"
    return payload["data"]


def update(client, publication_id, org=None, **fields):
    return mutate(
        client, "updatePublication",
        "mutation($i: UpdatePublicationInput!){ updatePublication(input:$i){ %s "
        "data { id title description authors } } }" % RESULT,
        {"i": {"id": publication_id, **fields}}, org,
    )


def delete(client, publication_id, org=None):
    return mutate(
        client, "deletePublication",
        "mutation($id: UUID!){ deletePublication(publicationId:$id){ %s } }" % RESULT,
        {"id": publication_id}, org,
    )


def publish(client, publication_id, org=None):
    return mutate(
        client, "publishPublication",
        "mutation($id: UUID!){ publishPublication(publicationId:$id){ %s data { id status } } }" % RESULT,
        {"id": publication_id}, org,
    )


def get(client, publication_id):
    """Return the whole getPublication body (data may be null with an error)."""
    return gql(
        client,
        "query($id: UUID!){ getPublication(publicationId:$id){ id title description authors status "
        "blocks { id position blockType title description fileName youtubeVideoId } } }",
        {"id": publication_id},
    )


def blocks(client, publication_id):
    return get(client, publication_id)["data"]["getPublication"]["blocks"]


def add_youtube(client, publication_id, url, title=None, description=None):
    return mutate(
        client, "addPublicationYoutubeBlock",
        "mutation($id: UUID!, $u: String!, $t: String, $d: String){ addPublicationYoutubeBlock("
        "publicationId:$id, youtubeUrl:$u, title:$t, description:$d){ %s "
        "data { id position youtubeVideoId title description } } }" % RESULT,
        {"id": publication_id, "u": url, "t": title, "d": description},
    )


def upload(client, mutation, field_args, file_name, content):
    """Multipart GraphQL upload (graphql-multipart-request-spec), one file as `$file`."""
    operations = {"query": mutation, "variables": {**field_args, "file": None}}
    resp = client.session.post(
        client.endpoint,
        data={"operations": json.dumps(operations), "map": json.dumps({"0": ["variables.file"]})},
        files={"0": (file_name, content)},
        # The session defaults to application/json; requests must set the multipart boundary.
        headers={"Content-Type": None},
        timeout=120,
    )
    resp.raise_for_status()
    body = resp.json()
    assert "errors" not in body, f"upload: GraphQL errors {body['errors']}"
    return next(iter(body["data"].values()))


def add_file(client, publication_id, file_name, content):
    return upload(
        client,
        "mutation($id: UUID!, $file: Upload!){ addPublicationFileBlock(publicationId:$id, file:$file){ %s "
        "data { id position fileName title blockType } } }" % RESULT,
        {"id": publication_id}, file_name, content,
    )


def errors_of(payload):
    """Flatten a payload's errors to {field or None: [messages]}."""
    errors = payload.get("errors") or {}
    out = {}
    for item in errors.get("fieldErrors") or []:
        out[item["field"]] = item["messages"]
    if errors.get("nonFieldErrors"):
        out[None] = errors["nonFieldErrors"]
    return out


def org_slug(client, name):
    for _ in range(3):  # under parallel load this query sometimes comes back as an error
        body = gql(client, "{ organizations { name slug } }")
        if body.get("data"):
            break
    assert body.get("data"), f"organizations query failed: {body.get('errors')}"
    orgs = body["data"]["organizations"]
    slug = next((o["slug"] for o in orgs if o["name"] == name), None)
    assert slug, f"organization {name!r} not found"
    return slug


def unpublish(client, publication_id, org=None):
    return mutate(
        client, "unpublishPublication",
        "mutation($id: UUID!){ unpublishPublication(publicationId:$id){ %s data { id status } } }" % RESULT,
        {"id": publication_id}, org,
    )


def complete_fields(client):
    """Every field publishing needs, with live resource type / sector / geography ids.

    Publishing now needs a linked contributor, not a saved name
    (DataSpaceBackend#384); `me` becomes the contributor.
    """
    lookups = gql(client, "{ resourceTypes { id } activeSectors(pagination: {limit: 1}) { id } geographies { id } }")["data"]
    if not lookups["resourceTypes"]:
        pytest.skip("no active resource types on this backend, so nothing can be published (DataSpaceBackend#217)")
    me = gql(client, "{ me { id } }")["data"]["me"]
    return {
        "title": unique_title("publish test"),
        "description": "Publication API test",
        "contributorIds": [me["id"]],
        "publicationDate": "2024-01-01",
        "resourceTypeId": lookups["resourceTypes"][0]["id"],
        "sectorIds": [lookups["activeSectors"][0]["id"]],
        "geographyIds": [int(lookups["geographies"][0]["id"])],
    }
