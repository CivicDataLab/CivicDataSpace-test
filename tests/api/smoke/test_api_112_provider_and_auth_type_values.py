# tests/api/smoke/test_api_112_provider_and_auth_type_values.py
#
# Every provider and authentication type a version provider (or model endpoint)
# can be saved with, including the ones with no UI path (BASIC, OAUTH2, CUSTOM,
# NONE, HUGGINGFACE, LLAMA_CUSTOM, ...), is stored as sent and read back by the
# owner through getAiModel / getModelEndpoints. Fake credentials only; URLs only
# on example.org; no model /call/ endpoint is used.
#
# The owner (account 5) builds a draft model with one version in its
# organization; it is deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PROVIDERS = ["OPENAI", "LLAMA_OLLAMA", "LLAMA_TOGETHER", "LLAMA_REPLICATE", "LLAMA_CUSTOM", "CUSTOM", "HUGGINGFACE"]
AUTH_TYPES = ["BEARER", "API_KEY", "BASIC", "OAUTH2", "CUSTOM", "NONE"]
FIELDS = ("id provider providerModelId apiEndpointUrl apiHttpMethod apiAuthType apiAuthHeaderName apiKey "
          "apiKeyPrefix hfAuthToken hfUsePipeline hfModelClass")
RESULT = "success errors { nonFieldErrors } data { %s }"
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % (RESULT % "id")
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % (RESULT % FIELDS)
READ_PROVIDERS = "query($m: Int!){ getAiModel(modelId:$m){ id versions { id providers { %s } } } }" % FIELDS
CREATE_ENDPOINT = "mutation($i: CreateModelEndpointInput!){ createModelEndpoint(input:$i){ %s } }" % (RESULT % "id authType")
READ_ENDPOINTS = "query($m: Int!){ getModelEndpoints(modelId:$m){ id authType authHeaderName } }"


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


def _stored(owner, parts, provider_id):
    body = run(owner, READ_PROVIDERS, {"m": parts["model"]})
    versions = data(body, "getAiModel", f"model {parts['model']}")["versions"]
    found = [p for v in versions for p in v["providers"] if p["id"] == provider_id]
    assert found, f"provider {provider_id} saved on version {parts['version']} of model {parts['model']} is not listed by getAiModel"
    return found[0]


def _save(owner, parts, **fields):
    sent = {"versionId": parts["version"], "apiEndpointUrl": "https://example.org/v1", **fields}
    created = ok(owner.gql(NEW_PROVIDER, {"i": sent}), "createVersionProvider", f"version {parts['version']} {fields}")
    return sent, created["id"]


def _mismatch(stored, sent):
    names = {"versionId": None, "provider": "provider", "apiEndpointUrl": "apiEndpointUrl"}
    return {k: (stored[names.get(k, k)], v) for k, v in sent.items() if names.get(k, k) and stored.get(names.get(k, k)) != v}


@pytest.mark.parametrize("provider", PROVIDERS)
def test_every_provider_value_reads_back(owner, parts, provider):
    sent, pid = _save(owner, parts, provider=provider, providerModelId=f"zz-auto-{provider.lower()}",
                      apiKey="key-test-not-real", apiKeyPrefix="Token")
    wrong = _mismatch(_stored(owner, parts, pid), {k: v for k, v in sent.items() if k != "versionId"})
    assert not wrong, f"provider {pid} ({provider}) on version {parts['version']} did not keep what was saved (stored, sent): {wrong}"


@pytest.mark.parametrize("auth", AUTH_TYPES)
def test_every_auth_type_reads_back_on_a_provider(owner, parts, auth):
    extra = {"apiKey": "user-test:key-test-not-real" if auth == "BASIC" else "key-test-not-real", "apiAuthHeaderName": "X-Zz-Auto-Auth", "apiKeyPrefix": "Basic" if auth == "BASIC" else "Bearer"}
    if auth == "NONE":
        extra = {}
    sent, pid = _save(owner, parts, provider="CUSTOM", apiAuthType=auth, **extra)
    stored = _stored(owner, parts, pid)
    wrong = _mismatch(stored, {k: v for k, v in sent.items() if k != "versionId"})
    assert not wrong, f"provider {pid} with auth type {auth} on version {parts['version']} did not keep what was saved (stored, sent): {wrong}"


def test_huggingface_fields_read_back(owner, parts):
    sent, pid = _save(owner, parts, provider="HUGGINGFACE", providerModelId="example/zz-auto", hfUsePipeline=True,
                      hfAuthToken="hf_test_not_real", hfModelClass="AutoModelForCausalLM")
    wrong = _mismatch(_stored(owner, parts, pid), {k: v for k, v in sent.items() if k != "versionId"})
    assert not wrong, f"HUGGINGFACE provider {pid} on version {parts['version']} did not keep what was saved (stored, sent): {wrong}"


@pytest.mark.parametrize("auth", AUTH_TYPES)
def test_every_auth_type_reads_back_on_an_endpoint(owner, parts, auth):
    created = ok(owner.gql(CREATE_ENDPOINT, {"i": {"modelId": parts["model"], "url": "https://example.org/v1", "authType": auth,
                                                   "authHeaderName": "X-Zz-Auto-Auth", "isPrimary": False}}),
                 "createModelEndpoint", f"model {parts['model']} auth {auth}")
    stored = {e["id"]: e for e in data(run(owner, READ_ENDPOINTS, {"m": parts["model"]}), "getModelEndpoints", f"model {parts['model']}")}
    assert created["id"] in stored, f"endpoint {created['id']} ({auth}) is not listed by getModelEndpoints for model {parts['model']}"
    assert (stored[created["id"]]["authType"], stored[created["id"]]["authHeaderName"]) == (auth, "X-Zz-Auto-Auth"), (
        f"endpoint {created['id']} of model {parts['model']} stored {stored[created['id']]} instead of authType {auth}")
