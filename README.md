# CivicDataSpace Automated Test Suite

[![smoke](https://img.shields.io/github/actions/workflow/status/CivicDataLab/CivicDataSpace-test/run-smoke.yml?branch=CI&label=smoke&logo=githubactions&logoColor=white)](https://github.com/CivicDataLab/CivicDataSpace-test/actions/workflows/run-smoke.yml)
[![keycloak tests](https://img.shields.io/github/actions/workflow/status/CivicDataLab/DataSpaceKeycloakTheme/auth-tests.yml?branch=main&label=keycloak%20tests&logo=githubactions&logoColor=white)](https://github.com/CivicDataLab/DataSpaceKeycloakTheme/actions/workflows/auth-tests.yml)
[![tests against](https://img.shields.io/badge/tests%20against-dev.civicdataspace.in-0A7D33)](https://dev.civicdataspace.in)
[![auth](https://img.shields.io/badge/auth-auth.civicdatalab.in-0A7D33)](https://auth.civicdatalab.in/realms/DataSpace)
[![pytest](https://img.shields.io/badge/pytest-Selenium-4D4D4D)](https://www.selenium.dev/)
[![python](https://img.shields.io/badge/Python-3.12-4D4D4D)](https://www.python.org/)

A Python + Selenium test framework for the CivicDataSpace platform, covering both **consumer** and **provider** workflows. Provider tests include dataset creation, UseCase creation, collaborative creation, profile editing, and organization workflows. Tests are organized into smoke, functional, and mobile suites; they produce JSON/Markdown/PDF reports (with embedded screenshots) and measure coverage. A GitHub Actions workflow runs everything on each push/PR.

---

## Table of Contents

1. [Project Overview](#project-overview)  
2. [Prerequisites](#prerequisites)  
3. [Installation & Setup](#installation--setup)  
4. [Environment Variables](#environment-variables)  
5. [Directory Structure](#directory-structure)  
6. [Running Tests Locally](#running-tests-locally)  
   - [Consumer Tests](#consumer-tests)  
   - [Provider Tests](#provider-tests)  
   - [Mobile Tests](#mobile-tests)  
7. [Generating Reports Locally](#generating-reports-locally)  
   - [JSON Reports](#json-reports)  
   - [Markdown & PDF Reports](#markdown--pdf-reports)  
   - [Coverage Reports](#coverage-reports)  
8. [GitHub Actions CI](#github-actions-ci)  
9. [Screenshots & Artifacts](#screenshots--artifacts)  
10. [Contributing](#contributing)  
11. [License](#license)  

---

## Project Overview

This repository implements a **Page Object Model (POM)**–based Selenium/pytest framework:

- **POM Structure**: Dedicated page classes under `pages/` and separate locator files under `locators/`.  
- **Test Suites**:  
  - `tests/consumer`  
    - `smoke/`, `functional/`, `mobile/`  
  - `tests/provider`  
    - `smoke/`, `functional/`, `mobile/`  
- **Logging & Waiting**: Uses explicit waits (`WebDriverWait`) and Python’s `logging` for detailed traceability.  
- **Reporting**:  
  - `pytest-json-report` plugin writes per-suite JSON files (`report-<flow>-<type>.json`).  
  - Custom `report_generator.py` combines JSON data into a single `report.json`, produces a human‐readable `TEST_REPORT.md` and a styled `TEST_REPORT.pdf` (with embedded failure screenshots).  
- **Coverage**: Runs `coverage run -m pytest` → `coverage report` → `coverage html`. A `.coveragerc` excludes CI/config scripts.  
- **CI Pipeline**: A single GitHub Actions YAML runs the entire matrix (consumer/provider × smoke/functional/mobile), merges JSON outputs, reruns under coverage, and publishes HTML, MD, and PDF artifacts.

---

## Prerequisites

- **macOS | Linux | Windows** with Python 3.9+.  
- [Git](https://git-scm.com/) for version control.  
- Optionally, [GitHub CLI (`gh`)](https://cli.github.com/) for repo creation.  
- **Google Chrome** (or Chromium) installed.  
- ChromeDriver binary (auto-managed by `webdriver-manager`, or install manually).  
- **Python packages** (see below).

---

## Installation & Setup

1. **Clone the repository**  
   ```bash
   git clone https://github.com/<your-username>/CivicDataSpace-test.git
   cd CivicDataSpace-test
   ```

2. **Create a virtual environment (recommended)**  
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # macOS/Linux
   # .venv\Scripts\activate    # Windows PowerShell
   ```

3. **Install dependencies**  
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
   Required packages include:
   - `pytest>=7.0.0`  
   - `pytest-json-report>=1.5.0`  
   - `selenium>=4.1.0`  
   - `webdriver-manager>=3.8.0`  
   - `coverage>=6.0`  
   - `reportlab>=3.6.0`  
   - `requests>=2.28.0`

4. **Create a `.env` file in the project root**  
   Copy the sample below (replace placeholder values as needed):
   ```
   HOME_URL_DEV=''
   URL='https://civicdataspace.in/'
   LOCAL='True'

   # Provider test credentials
   PROV_TEST_EMAIL=your_provider_email@example.com
   PROV_TEST_PASSWORD=YourP@ssword

   # Consumer test credentials (if needed)
   CON_TEST_EMAIL=your_consumer_email@example.com
   CON_TEST_PASSWORD=YourC0nsumerP@ss

   # Other secrets (if any)
   API_KEY=abcdef1234567890
   ```
   The framework uses `python-dotenv` (if installed) or `os.getenv()` to pick up base URLs and credentials.

---

## Environment Variables

- `URL` : Base URL of the site (e.g., `https://civicdataspace.in/`), used by all page classes.  
- `PROV_TEST_EMAIL` & `PROV_TEST_PASSWORD`: Provider-account credentials for “provider” flows.  
- `CON_TEST_EMAIL` & `CON_TEST_PASSWORD`: Consumer-account credentials (if/when consumer login is required).  
- `LOCAL` : Set to `'True'` if running locally vs CI. (Optional flag to change browser options.)  

Make sure to add `.env` to `.gitignore` so your secrets are never committed.

---

## Directory Structure

```
CivicDataSpace-test/
├── .github/
│   └── workflows/
│       └── test_and_report.yml       # GitHub Actions CI workflow
├── assets/
│   └── logo.png                      # (Optional) Company logo for PDF reports
├── locators/
│   ├── consumer/
│   │   ├── dataset_locators.py
│   │   ├── sectors_locators.py
│   │   ├── usecase_locators.py
│   │   ├── publishers_locators.py
│   │   ├── publisher_detail_locators.py
│   │   └── about_locators.py
│   └── provider/
│       ├── provider_homepage_locators.py
│       ├── login_locators.py
│       ├── my_dashboard_locators.py
│       ├── org_locators.py
│       ├── create_dataset_locators.py
│       ├── create_usecase_locators.py
│       ├── collaboratives_list_page_locators.py
│       ├── create_collaborative_locators.py
│       ├── update_profile_locators.py
│       └── ... (others as needed)
├── pages/
│   ├── base_page.py                  # Shared BasePage with common helpers
│   ├── home_page.py                  # POM for homepage (consumer/provider entry)
│   ├── consumer/
│   │   ├── dataset_page.py
│   │   ├── sectors_page.py
│   │   ├── usecase_page.py
│   │   ├── publishers_page.py
│   │   ├── publisher_detail_page.py
│   │   └── about_page.py
│   └── provider/
│       ├── login_page.py
│       ├── provider_home_page.py
│       ├── my_dashboard_page.py
│       ├── organizations_page.py
│       ├── create_dataset_page.py
│       ├── create_usecase_page.py
│       ├── collaboratives_list_page.py
│       ├── create_collaborative_page.py
│       ├── update_profile_page.py
│       └── ... (others as needed)
├── screenshots/                      # Auto-created: failure screenshots are captured here
│   └── ... (*.png)
├── tests/
│   ├── data/
│   │   ├── test_data.py                  # Test data constants (Dataset, UseCase, Collaborative, Profile)
│   │   └── sample_profile_image.png      # Sample image for uploads
│   ├── consumer/
│   │   ├── smoke/
│   │   │   └── test_con_flow.py
│   │   ├── functional/
│   │   │   └── test_consumer_functional_*.py
│   │   └── mobile/
│   │       └── test_consumer_mobile_*.py
│   └── provider/
│       ├── smoke/
│       │   ├── test_prv_001_login.py
│       │   ├── test_prv_002_ind_create_dataset.py
│       │   ├── test_prv_003_ind_create_usecase.py
│       │   ├── test_prv_004_ind_add_charts.py
│       │   ├── test_prv_005_ind_edit_profile.py
│       │   ├── test_prv_006_org_create_dataset.py
│       │   ├── test_prv_007_org_create_usecase.py
│       │   ├── test_prv_008_org_add_charts.py
│       │   ├── test_prv_009_org_edit_profile.py
│       │   ├── test_prv_010_ind_create_collaborative.py
│       │   └── test_prv_011_org_create_collaborative.py
│       ├── functional/
│       │   └── ...
│       └── mobile/
│           └── test_prv_mobile_*.py
├── conftest.py                       # Pytest fixtures, hooks, screenshot capture, report hooks
├── pytest.ini                        # Pytest configuration (markers, addopts, etc.)
├── .coveragerc                       # Coverage.py configuration
├── report_generator.py               # Reads report.json → builds TEST_REPORT.md + TEST_REPORT.pdf
├── requirements.txt                  # All Python dependencies
├── .env                              # (Ignored) Stores URL and credentials
└── README.md                         # ← You are here
```

---

## Test Data Structure

The framework uses centralized test data classes in `tests/data/test_data.py`:

- **DatasetTestData**: Dataset creation constants (name templates, descriptions, tags, sectors, geography, licenses)
- **UseCaseTestData**: UseCase creation constants (name templates, descriptions, URLs, SDG goals, sectors)
- **CollaborativeTestData**: Collaborative creation constants (name templates, summaries, platform URLs, dates, SDG goals)
- **ProfileTestData**: Profile editing constants (first name, last name, bio, social links)

Each class provides:
- Static template strings for reproducible test data
- Helper methods (e.g., `get_dataset_name()`, `get_use_case_name()`) that generate timestamped unique values
- `get_all_data()` methods that return complete data dictionaries for form filling

This centralized approach ensures:
- Consistent test data across all test files
- Easy maintenance and updates
- Database constraint compliance (e.g., varchar limits)
- Unique identifiers for parallel test execution

---

## Running Tests Locally

All test suites rely on **ChromeDriver**, managed automatically by `webdriver-manager` or via `CHROMEDRIVER_PATH` environment variable. By default, tests run in **headed** mode unless you explicitly set headless.

### Provider Test Coverage

The provider smoke test suite includes comprehensive end-to-end workflows:

- **PRV_001**: Login flow (individual user)
- **PRV_002-004**: Individual user workflows
  - Dataset creation
  - UseCase creation
  - Chart/visualization addition
- **PRV_005**: Individual profile editing
- **PRV_006-008**: Organization workflows
  - Dataset creation (as organization)
  - UseCase creation (as organization)
  - Chart/visualization addition (as organization)
- **PRV_009**: Organization profile editing
- **PRV_010-011**: Collaborative creation workflows
  - Individual user collaborative creation
  - Organization collaborative creation

Resources on a collaborative (datasets, use cases, publications and events, DataSpaceFrontend#604) are covered across the suites:

- **PRV_FUNC_314**: the Resources card: find, connect and remove an item of each kind, filter chips, a new publication and
  a new event, required fields, read-only once published, keyboard use, 390px width, the whole journey to the public page, Retry, a slow connection
- **PRV_FUNC_315**: Preview Collaborative on a draft shows its public page to the owner, and a 404 without a session.
- **PRV_FUNC_290-291**: a new use case and a new dataset from the card (291 also covers the use case editor's dataset sheet)
- **CON_FUNC_309**: the public page shows a section per connected kind, and its cards open the right pages
- **API_197**: linking and unlinking events, who may, and which connected item is enough to publish
- **API_172**: an unpublished linked record drops out for readers

314, 309a, 197 and the event case of 172 skip until the pull requests named in `tests/api/collaborative_links.py` are deployed.

Publish review (only an organisation's admins publish; editors submit for review) is covered across the suites:

- **API_FUNC_011**: the whole cycle for dataset, prompt, AI model, use case, collaborative, publication, event, chart and
  chart image, on an editor's record and on an admin's: refused direct publish, submit, lock, send back, resubmit, withdraw, approve
- **API_FUNC_012**: outsiders, view-only members and other organisations' admins; incomplete items; a pending item's parts;
  publishing through an update; linking the organisation's own drafts; individual records, which still publish directly
- **PRV_032**: the browser journey (editor submits, admin sends back, editor resubmits, admin approves, public page)
- **PRV_FUNC_320**: what each role sees while an item waits or is live, and the Reviews page
- **API_198**: the helpers' own tests (no network)

Unpublish requests (an editor asks an admin to take a live item down) are **API_FUNC_013** (request, decline, withdraw,
approve and the refusals, per kind) and **PRV_FUNC_321** (the browser journey); they wait for `BE_UNPUB_PR` / `FE_UNPUB_PR`.

All but API_198 skip until the pull requests named by `BE_PR` / `FE_PR` in `tests/api/review.py` are deployed. They need
accounts 4 and 5, with the roles listed in `.env.example`. API_160, 170 and 180 expect an editor to be refused once the
backend reports the review flow, and to publish before that.

Each test uses the **Page Object Model** with dedicated locators, page classes, and test data from `tests/data/test_data.py`.

### Security, performance, load and stress (opt-in)

Four extra categories live under `tests/api/security`, `tests/api/performance` and
`tests/api/load` (stress sits with load). They carry only their own marker, so the
smoke/functional/regression selections used by push, PR and the default dispatch never
pick them up.

| Marker | What | Run |
|---|---|---|
| `security` | headers, cookie flags, CORS, error leakage, exposed paths, a 5-request login probe | `pytest tests/api/security -m security` |
| `performance` | p50/p95 budgets over 20 sequential GETs (`PERF_P50_S`, `PERF_P95_S`, `PERF_REQUESTS`) | `pytest tests/api/performance -m performance` |
| `load` / `stress` | guarded read-only load and stepped ramp | `RUN_LOAD_TESTS=1 pytest tests/api/load -m "load or stress"` |

Load and stress refuse to run without `RUN_LOAD_TESTS=1`, refuse any target that is or
resolves to production, default to 5 concurrent for 10 s (`LOAD_CONCURRENCY`,
`LOAD_DURATION_S`; hard ceiling 50 and 60 s), stop at the first 429 or 5xx burst, and only
send GETs or anonymous GraphQL queries. The rules live in `tests/api/load/safety.py`.

### 1. Consumer Tests

Run only the consumer smoke tests:
```bash
pytest tests/consumer/smoke --json-report --json-report-file=report-consumer-smoke.json -q
```

Run consumer functional tests:
```bash
pytest tests/consumer/functional --json-report --json-report-file=report-consumer-functional.json -q
```

Run consumer mobile tests:
```bash
pytest tests/consumer/mobile --json-report --json-report-file=report-consumer-mobile.json -q
```

### 2. Provider Tests

Run provider smoke (login) tests:
```bash
pytest tests/provider/smoke --json-report --json-report-file=report-provider-smoke.json -q
```

Run provider functional tests:
```bash
pytest tests/provider/functional --json-report --json-report-file=report-provider-functional.json -q
```

Run provider mobile tests (if implemented):
```bash
pytest tests/provider/mobile --json-report --json-report-file=report-provider-mobile.json -q
```

### 3. Run All Tests in One Go

If you want to run **every** test in one invocation (no JSON report), simply:
```bash
pytest -q
```
This will execute both `consumer/` and `provider/` suites in smoke/functional/mobile subfolders.

---

## Generating Reports Locally

### JSON Reports

Each `pytest ... --json-report --json-report-file=report-<flow>-<type>.json` produces a JSON file in the working directory. Example:
```
report-consumer-smoke.json
report-provider-functional.json
report-provider-mobile.json
```

You can merge them manually or let `report_generator.py` do it.

### Markdown & PDF Reports

After you have one (or more) `report-*.json`, merge them into a single `report.json`:

```bash
python << 'EOF'
import json, glob, os
merged = {"root": os.getcwd(), "tests": []}

for fname in glob.glob("report-*.json"):
    data = json.load(open(fname, "r", encoding="utf-8"))
    merged["tests"].extend(data.get("tests", []))

# Basic summary
total  = len(merged["tests"])
passed = sum(1 for t in merged["tests"] if t.get("outcome")=="passed")
failed = sum(1 for t in merged["tests"] if t.get("outcome")=="failed")
merged["summary"] = {"
... (truncated for brevity) ...
