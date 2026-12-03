# tests/api/smoke/test_api_113_model_type_and_lifecycle_values.py
#
# Every model type, model provider and version lifecycle stage the schema
# accepts is stored as sent and read back by the owner through getAiModel,
# including values no UI form offers.
#
# The owner (account 5) builds a draft model with one version in its
# organization; it is deleted at teardown. The model stays a draft (status is
# never changed by these calls). Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

MODEL_TYPES = ["TRANSLATION", "TEXT_GENERATION", "SUMMARIZATION", "QUESTION_ANSWERING", "SENTIMENT_ANALYSIS",
               "TEXT_CLASSIFICATION", "NAMED_ENTITY_RECOGNITION", "TEXT_TO_SPEECH", "SPEECH_TO_TEXT", "OTHER"]
PROVIDERS = ["OPENAI", "LLAMA_OLLAMA", "LLAMA_TOGETHER", "LLAMA_REPLICATE", "LLAMA_CUSTOM", "CUSTOM", "HUGGINGFACE"]
STAGES = ["DEVELOPMENT", "TESTING", "BETA", "STAGING", "PRODUCTION", "DEPRECATED", "RETIRED"]
READ = "query($m: Int!){ getAiModel(modelId:$m){ id status modelType provider isPublic versions { id lifecycleStage } } }"
RESULT = "success errors { nonFieldErrors } data { id }"
UPDATE_MODEL = "mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ %s } }" % RESULT
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % RESULT
UPDATE_VERSION = "mutation($i: UpdateAIModelVersionInput!){ updateAiModelVersion(input:$i){ %s } }" % RESULT


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def parts(owner):
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        version = ok(owner.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}), "createAiModelVersion", f"model {model}")["id"]
        yield {"model": model, "version": version}
    finally:
        delete(owner, "aimodel", model)


def _model(owner, model):
    return data(run(owner, READ, {"m": model}), "getAiModel", f"model {model}")


@pytest.mark.parametrize("field,values", [("modelType", MODEL_TYPES), ("provider", PROVIDERS)])
def test_every_model_enum_value_reads_back(owner, parts, field, values):
    model = parts["model"]
    status = _model(owner, model)["status"]
    for value in values:
        ok(owner.gql(UPDATE_MODEL, {"i": {"id": model, field: value}}), "updateAiModel", f"model {model} {field}={value}")
        got = _model(owner, model)
        assert got[field] == value and got["status"] == status and not got["isPublic"], (
            f"model {model} read {field}={got[field]}, status {got['status']} (was {status}), isPublic {got['isPublic']} after saving {field}={value}")


def test_every_lifecycle_stage_reads_back(owner, parts):
    model, version = parts["model"], parts["version"]
    for stage in STAGES:
        ok(owner.gql(UPDATE_VERSION, {"i": {"id": version, "lifecycleStage": stage}}), "updateAiModelVersion", f"version {version} {stage}")
        got = next(v for v in _model(owner, model)["versions"] if v["id"] == version)["lifecycleStage"]
        assert got == stage, f"version {version} of model {model} reads lifecycleStage {got} after saving {stage}"


@pytest.mark.parametrize("stage", STAGES)
def test_version_created_with_each_lifecycle_stage(owner, parts, stage):
    model = parts["model"]
    created = ok(owner.gql(NEW_VERSION, {"i": {"modelId": model, "version": f"zz-{stage.lower()}", "lifecycleStage": stage,
                                               "isLatest": False}}), "createAiModelVersion", f"model {model} {stage}")["id"]
    got = next((v for v in _model(owner, model)["versions"] if v["id"] == created), None)
    assert got and got["lifecycleStage"] == stage, f"version {created} of model {model} created with {stage} reads {got}"
