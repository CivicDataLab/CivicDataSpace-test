# tests/consumer/functional/conftest.py
#
# API-side setup for the consumer published-values tests: each fixture creates
# an entity with distinctive values through GraphQL, publishes it, and
# unpublishes + deletes it on teardown. The browser then only reads.

import uuid

import pytest

from tests.api.conftest import (  # noqa: F401  (re-exported fixtures)
    anon_graphql_client, api_base_url, auth_token, graphql_client, keycloak_config, token_source,
)
from tests.api import publications as pub
from tests.api.collaborative_links import link_mutation
from tests.api.publications import gql
from tests.api.publish_ready import PNG_1PX, _upload, add_logo, add_resource, connect_dataset

TITLE_TAIL = "जल डेटा 🌊"


def _ok(body, name=None):
    assert "errors" not in body, body["errors"]
    data = body["data"][name] if name else body["data"]
    assert not (isinstance(data, dict) and data.get("messages")), data
    return data


@pytest.fixture(scope="module")
def taxonomy(graphql_client):
    """Two distinct sectors, one SDG and one geography, read live."""
    data = _ok(gql(graphql_client, "{ sectors { id name } allSdgs { id name code } geographies { id name } }"))
    sectors = sorted(data["sectors"], key=lambda s: s["name"])
    assert len(sectors) >= 2, "need two sectors for the exclude-filter case"
    return {
        "sector": sectors[0], "other_sector": sectors[1],
        "sdg": data["allSdgs"][0],
        "geography": sorted(data["geographies"], key=lambda g: g["name"])[0],
    }


def _title(kind):
    return f"[qa-matrix] {kind} {uuid.uuid4().hex[:6]} {TITLE_TAIL}"


@pytest.fixture(scope="module")
def published_dataset(graphql_client, taxonomy):
    ds_id = _ok(gql(graphql_client, "mutation{ addDataset(createInput:{datasetType: DATA}){ data { id } } }"),
                "addDataset")["data"]["id"]
    tag = f"qamatrix{uuid.uuid4().hex[:5]}"
    values = {"id": ds_id, "title": _title("dataset"), "license": "CC_BY_SA_4_0_ATTRIBUTION_SHARE_ALIKE",
              "tag": tag, "description": f"qa-matrix consumer values check {TITLE_TAIL}", **taxonomy}
    try:
        gql(graphql_client, "mutation($i: UpdateDatasetInput!){ updateDataset(updateDatasetInput:$i){ ... on TypeDataset { id } } }",
            {"i": {"dataset": ds_id, "title": values["title"], "description": values["description"],
                   "license": values["license"], "accessType": "PUBLIC", "tags": [tag]}})
        _ok(gql(graphql_client, "mutation($i: UpdateMetadataInput!){ addUpdateDatasetMetadata(updateMetadataInput:$i){ "
                "success data { id } } }",
            {"i": {"dataset": ds_id, "metadata": [], "description": values["description"], "tags": [tag],
                   "sectors": [taxonomy["sector"]["id"]], "geographies": [int(taxonomy["geography"]["id"])],
                   "license": values["license"], "accessType": "PUBLIC"}}), "addUpdateDatasetMetadata")
        add_resource(graphql_client, ds_id)
        _ok(gql(graphql_client, "mutation($id: UUID!){ publishDataset(datasetId:$id){ ... on TypeDataset { status } } }",
                {"id": ds_id}), "publishDataset")
        yield values
    finally:
        gql(graphql_client, "mutation($id: UUID!){ unPublishDataset(datasetId:$id){ ... on TypeDataset { id } } }", {"id": ds_id})
        gql(graphql_client, "mutation($id: UUID!){ deleteDataset(datasetId:$id) }", {"id": ds_id})


def _publish_kind(client, kind, arg, item_id):
    return _ok(gql(client, "mutation($i: String!){ publish%s(%s:$i){ ... on Type%s { status } ... on OperationInfo { messages { message } } } }"
                   % (kind, arg, kind), {"i": item_id}), f"publish{kind}")


def unpublish_kind(client, kind, item_id):
    arg = "useCaseId" if kind == "UseCase" else "collaborativeId"
    return gql(client, "mutation($i: String!){ unpublish%s(%s:$i){ ... on Type%s { status } } }" % (kind, arg, kind), {"i": item_id})


def _usecase_like(client, taxonomy, kind, metadata_mutation, metadata_input, connect=None):
    """Create, fill and publish a UseCase or Collaborative; yields its values.

    `connect(item_id)` links what it should hold; by default that is any public dataset.
    """
    lower = "useCase" if kind == "UseCase" else "collaborative"
    arg = f"{lower}Id"
    item_id = _ok(gql(client, "mutation{ add%s { ... on Type%s { id } } }" % (kind, kind)), f"add{kind}")["id"]
    tag = f"qamatrix{uuid.uuid4().hex[:5]}"
    values = {"id": item_id, "title": _title(lower), "tag": tag,
              "summary": f"qa-matrix summary {TITLE_TAIL}", "platform_url": "https://example.org/qa-matrix",
              "started_on": "2024-01-15", "completed_on": "2025-06-30", **taxonomy}
    fields = {"id": item_id, "title": values["title"], "summary": values["summary"],
              "platformUrl": values["platform_url"], "startedOn": values["started_on"],
              "completedOn": values["completed_on"]}
    if kind == "UseCase":
        fields["runningStatus"] = "COMPLETED"
    try:
        _ok(gql(client, "mutation($d: %sInputPartial!){ update%s(data:$d){ id urlSlug } }" % (kind, kind), {"d": fields}))
        _ok(gql(client, "mutation($i: %s!){ %s(updateMetadataInput:$i){ ... on Type%s { id } ... on OperationInfo { messages { message } } } }"
                % (metadata_input, metadata_mutation, kind),
                {"i": {"id": item_id, "metadata": [], "tags": [tag], "sectors": [taxonomy["sector"]["id"]],
                       "sdgs": [taxonomy["sdg"]["id"]], "geographies": [int(taxonomy["geography"]["id"])]}}),
            metadata_mutation)
        if kind == "UseCase":
            add_logo(client, kind, item_id)
        if connect:
            connect(item_id)
        else:
            connect_dataset(client, kind, item_id)
        _publish_kind(client, kind, arg, item_id)
        values["slug"] = _ok(gql(client, "query($p: ID!){ %s(pk:$p){ urlSlug } }" % lower, {"p": item_id}), lower)["urlSlug"]
        yield values
    finally:
        unpublish_kind(client, kind, item_id)
        gql(client, "mutation($i: String!){ delete%s(%s:$i) }" % (kind, arg), {"i": item_id})


@pytest.fixture(scope="module")
def published_usecase(graphql_client, taxonomy):
    yield from _usecase_like(graphql_client, taxonomy, "UseCase", "addUpdateUsecaseMetadata", "UpdateUseCaseMetadataInput")


@pytest.fixture(scope="module")
def published_collaborative(graphql_client, taxonomy):
    yield from _usecase_like(graphql_client, taxonomy, "Collaborative", "addUpdateCollaborativeMetadata",
                             "UpdateCollaborativeMetadataInput")


@pytest.fixture(scope="module")
def public_ai_model(graphql_client, taxonomy):
    tag = f"qamatrix{uuid.uuid4().hex[:5]}"
    values = {"name": f"qa-matrix-{uuid.uuid4().hex[:8]}", "title": _title("model"), "tag": tag,
              "description": f"qa-matrix model description {TITLE_TAIL}",
              "model_type": "SUMMARIZATION", "domain": "AGRICULTURE", **taxonomy}
    body = gql(graphql_client, "mutation($i: CreateAIModelInput!){ createAiModel(input:$i){ success errors { nonFieldErrors } data { id } } }",
               {"i": {"modelType": values["model_type"], "provider": "CUSTOM", "name": values["name"],
                      "displayName": values["title"], "description": values["description"], "domain": values["domain"],
                      "tags": [tag], "sectors": [taxonomy["sector"]["id"]],
                      "geographies": [int(taxonomy["geography"]["id"])], "isPublic": True}})
    created = _ok(body, "createAiModel")
    assert created["success"], created
    values["id"] = int(created["data"]["id"])
    try:
        # isPublic alone is a draft, hidden from the public since DataSpaceBackend#306;
        # status ACTIVE publishes it.
        activated = _ok(gql(graphql_client, "mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success } }",
                            {"i": {"id": values["id"], "status": "ACTIVE"}}), "updateAiModel")
        assert activated["success"], activated
        yield values
    finally:
        gql(graphql_client, "mutation($id: Int!){ deleteAiModel(modelId:$id){ success } }", {"id": values["id"]})


@pytest.fixture(scope="module")
def published_publication(graphql_client):
    """A publication with two contributors, a PDF, a video, a link and a licence, published through the API."""
    lookups = _ok(gql(graphql_client, "{ resourceTypes { id name } activeSectors(pagination: {limit: 1}) { id name } geographies { id name } }"))
    if not lookups["resourceTypes"]:
        pytest.skip("no active resource types on this backend, so nothing can be published (DataSpaceBackend#217)")
    tail = uuid.uuid4().hex[:6]
    # Contributors are users since DataSpaceBackend#333; the old `authors` names are no longer shown.
    me = _ok(gql(graphql_client, "{ me { id fullName } }"), "me")
    values = {
        "title": f"[qa-matrix] publication {tail} {TITLE_TAIL}", "description": f"qa-matrix publication description {tail}",
        "authors": [me["fullName"]], "publicationDate": "2024-03-05",
        "license": "CC_BY_4_0_ATTRIBUTION", "externalSourceLink": f"https://example.org/qa-matrix/{tail}",
        "resource_type": lookups["resourceTypes"][0], "sector": lookups["activeSectors"][0], "geography": lookups["geographies"][0],
        "file_name": f"qa-matrix-{tail}.pdf",
    }
    created = pub.create(
        graphql_client, title=values["title"], description=values["description"], contributorIds=[me["id"]],
        publicationDate=values["publicationDate"], license=values["license"], externalSourceLink=values["externalSourceLink"],
        resourceTypeId=values["resource_type"]["id"], sectorIds=[values["sector"]["id"]],
        geographyIds=[int(values["geography"]["id"])],
    )
    values["id"] = values["slug"] = created["id"]  # the slug gains a suffix when published; the id always opens the page
    try:
        assert pub.add_file(graphql_client, created["id"], values["file_name"], pub.PDF_BYTES)["success"]
        assert pub.add_youtube(graphql_client, created["id"], "https://youtu.be/dQw4w9WgXcQ")["success"]
        published = pub.publish(graphql_client, created["id"])
        assert published["success"], published["errors"]
        yield values
    finally:
        pub.unpublish(graphql_client, created["id"])
        pub.delete(graphql_client, created["id"])


@pytest.fixture(scope="module")
def published_event(graphql_client):
    values = {"title": _title("event"), "location": f"QA Hall {uuid.uuid4().hex[:6]}"}
    created = _ok(gql(graphql_client, "mutation($i: CreateEventInput!){ createEvent(input:$i){ success data { id } } }",
                      {"i": {"name": values["title"], "location": values["location"], "startDate": "2030-01-01",
                             "endDate": "2030-01-02", "lumaEmbed": "https://lu.ma/embed/event/evt-zzauto/simple"}}), "createEvent")
    values["id"] = created["data"]["id"]
    try:
        published = _ok(gql(graphql_client, "mutation($id: UUID!){ publishEvent(eventId:$id){ success errors { nonFieldErrors } "
                            "data { urlSlug } } }", {"id": values["id"]}), "publishEvent")
        assert published["success"], published["errors"]
        values["slug"] = published["data"]["urlSlug"]
        yield values
    finally:
        gql(graphql_client, "mutation($id: UUID!){ unpublishEvent(eventId:$id){ success } }", {"id": values["id"]})
        gql(graphql_client, "mutation($id: UUID!){ deleteEvent(eventId:$id){ success } }", {"id": values["id"]})


@pytest.fixture(scope="module")
def collaborative_with_every_kind(graphql_client, taxonomy, published_dataset, published_usecase,
                                  published_publication, published_event):
    """A published collaborative linked to one published record of each kind; `items` holds their values."""
    items = {"dataset": published_dataset, "usecase": published_usecase,
             "publication": published_publication, "event": published_event}

    def connect(item_id):
        for kind, item in items.items():
            _ok(gql(graphql_client, link_mutation(kind), {"c": item_id, "r": item["id"]}))

    for values in _usecase_like(graphql_client, taxonomy, "Collaborative", "addUpdateCollaborativeMetadata",
                                "UpdateCollaborativeMetadataInput", connect):
        yield {**values, "items": items}


UPDATE_IMAGE = ("mutation($i: ResourceChartImageInputPartial!){ updateResourceChartImage(input:$i){ "
                "... on TypeResourceChartImage { id name status } ... on OperationInfo { messages { message } } } }")


def set_image_chart(client, dataset_id, image_id, name, description):
    body = _upload(client, UPDATE_IMAGE, {"i": {"id": image_id, "dataset": dataset_id, "name": name, "description": description, "image": None}},
                   "variables.i.image", "chart.png", PNG_1PX)
    return _ok(body, "updateResourceChartImage")


@pytest.fixture(scope="module")
def image_chart(graphql_client, published_dataset):
    """A draft image chart on the published dataset; the test publishes, edits and removes it."""
    ds_id = published_dataset["id"]
    chart = _ok(gql(graphql_client, "mutation($d: UUID!){ addResourceChartImage(dataset:$d){ ... on TypeResourceChartImage { id } } }",
                    {"d": ds_id}), "addResourceChartImage")
    values = {"id": chart["id"], "dataset": ds_id, "name": f"[qa-matrix] image chart {uuid.uuid4().hex[:6]}"}
    set_image_chart(graphql_client, ds_id, chart["id"], values["name"], "qa-matrix image chart")
    yield values
    gql(graphql_client, "mutation($i: UUID!){ unpublishResourceChartImage(resourceChartImageId:$i) }", {"i": chart["id"]})
    gql(graphql_client, "mutation($i: UUID!){ deleteResourceChartImage(resourceChartImageId:$i) }", {"i": chart["id"]})
