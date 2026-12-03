# tests/api/smoke/test_api_116_framework_class_domain_status_values.py
#
# The remaining AI model enums: a provider's framework (pt, tf) and Huggingface
# model class, the model's domain, and the non-public model statuses are stored
# as sent and read back by the owner through getAiModel; values outside each
# list are refused. ACTIVE and APPROVED are left out on purpose (they make a
# model searchable); the model stays private and a draft-owned zz-auto record.
#
# The owner (account 5) builds a draft model with one version and one provider
# in its organization; it is deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

FRAMEWORKS = ["pt", "tf"]
HF_CLASSES = ["AutoModelForCausalLM", "AutoModelForSeq2SeqLM", "AutoModelForSequenceClassification", "AutoModelForNextSentencePrediction",
              "AutoModelForMultipleChoice", "AutoModelForTokenClassification", "AutoModelForQuestionAnswering", "AutoModelForMaskedLM"]
DOMAINS = ["HEALTHCARE", "EDUCATION", "LEGAL", "FINANCE", "AGRICULTURE", "ENVIRONMENT", "GOVERNMENT", "TECHNOLOGY", "SCIENCE",
           "SOCIAL_SERVICES", "TRANSPORTATION", "ENERGY", "GENERAL", "OTHER"]
STATUSES = ["REGISTERED", "VALIDATING", "AUDITING", "FLAGGED", "DEPRECATED", "DRAFT"]
RESULT = "success errors { nonFieldErrors } data { id }"
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % RESULT
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % RESULT
UPDATE_PROVIDER = "mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ %s } }" % RESULT
UPDATE_MODEL = "mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ %s } }" % RESULT
READ = "query($m: Int!){ getAiModel(modelId:$m){ id status domain isPublic versions { providers { id framework hfModelClass } } } }"


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def parts(owner):
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        version = ok(owner.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}), "createAiModelVersion", f"model {model}")["id"]
        provider = ok(owner.gql(NEW_PROVIDER, {"i": {"versionId": version, "provider": "HUGGINGFACE", "apiEndpointUrl": "https://example.org/v1",
                                                     "apiAuthType": "NONE", "providerModelId": "example/zz-auto"}}),
                      "createVersionProvider", f"version {version}")["id"]
        yield {"model": model, "provider": provider}
    finally:
        delete(owner, "aimodel", model)


def _model(owner, model):
    return data(run(owner, READ, {"m": model}), "getAiModel", f"model {model}")


def _provider(owner, parts):
    found = [p for v in _model(owner, parts["model"])["versions"] for p in v["providers"] if p["id"] == parts["provider"]]
    assert found, f"provider {parts['provider']} is not listed on model {parts['model']}"
    return found[0]


def _refused(body, name):
    payload = (body.get("data") or {}).get(name)
    return "errors" in body or not payload or not payload["success"]


@pytest.mark.parametrize("field,values", [("framework", FRAMEWORKS), ("hfModelClass", HF_CLASSES)])
def test_provider_value_reads_back(owner, parts, field, values):
    for value in values:
        ok(owner.gql(UPDATE_PROVIDER, {"i": {"id": parts["provider"], field: value}}), "updateVersionProvider", f"provider {parts['provider']} {field}={value}")
        got = _provider(owner, parts)[field]
        assert got == value, f"provider {parts['provider']} of model {parts['model']} reads {field}={got} after saving {value}"


@pytest.mark.parametrize("field,bad", [("framework", "zz-not-a-framework"), ("hfModelClass", "zz-NotAModelClass")])
def test_provider_unknown_value_is_refused(owner, parts, field, bad):
    before = _provider(owner, parts)[field]
    body = owner.gql(UPDATE_PROVIDER, {"i": {"id": parts["provider"], field: bad}})
    assert _refused(body, "updateVersionProvider"), f"provider {parts['provider']} of model {parts['model']} accepted {field}={bad}: {body}"
    assert _provider(owner, parts)[field] == before, f"provider {parts['provider']} stored {field} after it was refused"


def test_every_domain_reads_back(owner, parts):
    model = parts["model"]
    for value in DOMAINS:
        ok(owner.gql(UPDATE_MODEL, {"i": {"id": model, "domain": value}}), "updateAiModel", f"model {model} domain={value}")
        got = _model(owner, model)
        assert got["domain"] == value and not got["isPublic"], f"model {model} reads domain {got['domain']}, isPublic {got['isPublic']} after saving {value}"


def test_every_private_status_reads_back(owner, parts):
    model = parts["model"]
    for value in STATUSES:
        ok(owner.gql(UPDATE_MODEL, {"i": {"id": model, "status": value}}), "updateAiModel", f"model {model} status={value}")
        got = _model(owner, model)
        assert got["status"] == value and not got["isPublic"], f"model {model} reads status {got['status']}, isPublic {got['isPublic']} after saving {value}"


@pytest.mark.parametrize("field,bad", [("domain", "ZZ_NOT_A_DOMAIN"), ("status", "ZZ_NOT_A_STATUS")])
def test_model_unknown_value_is_refused(owner, parts, field, bad):
    before = _model(owner, parts["model"])[field]
    body = owner.gql(UPDATE_MODEL, {"i": {"id": parts["model"], field: bad}})
    assert _refused(body, "updateAiModel"), f"model {parts['model']} accepted {field}={bad}: {body}"
    assert _model(owner, parts["model"])[field] == before, f"model {parts['model']} stored {field} after it was refused"
