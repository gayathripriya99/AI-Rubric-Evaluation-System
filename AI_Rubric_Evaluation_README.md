# AI Rubric Evaluation System

## Project Roadmap, Current Status & Recruiter Demo Plan

**Last updated:** 11 December 2026\
**GitHub repository:** `gayathripriya99/AI-Rubric-Evaluation-System`\
**Local project:**
`E:\Learning Journey November 2026\Auto evaluation Rubric system`

------------------------------------------------------------------------

## 1. Project overview

The **AI Rubric Evaluation System** is an assessment platform that helps
educators evaluate student submissions against clearly defined scoring
rubrics. It combines AI-assisted evaluation with human review and
approval, while providing separate workflows for students, reviewers and
administrators.

### Technology stack

  -----------------------------------------------------------------------
  Layer                               Technologies
  ----------------------------------- -----------------------------------
  Frontend                            React, Vite, JavaScript, CSS

  Backend                             Python, FastAPI

  Database                            PostgreSQL, SQLAlchemy, Psycopg

  AI and orchestration                Ollama, Qwen 2.5 1.5B, LangChain,
                                      LangGraph

  Retrieval and embeddings            FAISS, Sentence Transformers
                                      (`all-MiniLM-L6-v2`)

  Testing                             Pytest, HTTPX

  Build and CI                        Vite production build, GitHub
                                      Actions workflow (local file
                                      reviewed)
  -----------------------------------------------------------------------

### User roles

-   **Student:** views assessments, submits answers and checks
    evaluation results.
-   **Reviewer:** handles assigned manual reviews and submits feedback.
-   **Administrator:** manages users, assessments, rubrics, reviewer
    assignments and analytics.

------------------------------------------------------------------------

## 2. Verified status as of 11 December 2026

  Check                                    Latest reported result
  ---------------------------------------- --------------------------------------
  Backend automated tests                  **121 passed**, 1 deprecation warning
  Frontend production build                Passed
  Backend dependency check (`pip check`)   No broken requirements
  Backend API schema endpoint              HTTP 200
  Frontend local server                    HTTP 200
  CI workflow file                         Exists locally; currently untracked
  GitHub Actions run                       Not yet verified
  Public deployment                        Not yet verified

**Interpretation:** Local tests and smoke checks have passed. GitHub
Actions and the public deployment must still be run and verified
separately. Do not describe the project as publicly deployed until its
live URLs and end-to-end behavior have been tested.

### Known warning and issues to revisit

-   The backend test run emitted a LangChain Community FAISS deprecation
    warning from `rag/rag_pipeline.py`.
-   Previously observed AI feedback for some Restaurant Operations
    questions appeared unrelated to the question. Recheck retrieval
    context and feedback relevance.
-   Previously observed analytics formatting/performance display issues
    need a fresh verification.
-   A prior local CORS check reported a disallowed origin for
    `http://localhost:5174`; confirm the intended frontend origin
    configuration before deployment.

------------------------------------------------------------------------

## 3. Roadmap and phase tracker

The core objective is a **stable, accessible, zero-cost recruiter
demo**. The phases below distinguish completed local verification from
work that still needs evidence.

  -----------------------------------------------------------------------
  Phase                   Scope                   Status
  ----------------------- ----------------------- -----------------------
  0                       Local environment and   Complete (historical
                          baseline verification   baseline)

  1                       Git review, safe        In progress
                          staging, commit and
                          push

  2                       Frontend production     Complete
                          build verification

  3                       Student and reviewer    Substantially complete;
                          workflow checks         a few outcomes need
                                                  reconfirmation

  4                       Administrator workflow  Substantially complete;
                          checks                  final review details
                                                  need reconfirmation

  5                       Triage AI feedback and  Pending
                          analytics issues

  6                       Regression checks and   Local checks passed;
                          GitHub Actions          GitHub run pending
                          verification

  7                       Zero-cost public        Pending
                          deployment and
                          configuration

  8                       Recruiter demo,         Pending
                          documentation and final
                          acceptance
  -----------------------------------------------------------------------

### Phase 1 --- Git review and safe push

**Known state** - Current branch: `main`. - Last recorded commit:
`d785cb6` --- `Flow_ dashborad login`. - The latest recorded `HEAD`
matched `origin/main`, but the working tree contained numerous local
changes. - `.github/workflows/ci.yml`, tests and several dependency
files are currently untracked. - The root `.gitignore` is untracked and
has been updated with exclusions for duplicate recovery copies and ZIP
archives. - `git diff --check` previously showed no whitespace errors.
Git also printed LF-to-CRLF conversion warnings; these are line-ending
notices, not test failures.

**Next actions** 1. Finish reviewing tracked modifications and untracked
source files. 2. Confirm that required source, test, dependency and
workflow files are included. 3. Exclude duplicate backend folders,
recovery ZIP files, local secrets, virtual environments and generated
artifacts. 4. Inspect the staged diff before committing. 5. Commit and
push only after the staged content is understood. 6. Confirm the remote
branch contains the intended commit.

**Safety rule:** Do not use `git reset --hard`, `git clean`, bulk
deletion or blind `git add .` while the working tree contains unreviewed
work.

### Phase 2 --- Frontend production build

**Verified:** `npm run build` completed successfully using Vite 8.3.7.
The reported output included 53 transformed modules.

**Acceptance:** Run the production build again after any frontend
changes and confirm it exits successfully.

### Phase 3 --- Student and reviewer workflows

**Previously tested** - Reviewer login and dashboard access. - Assigned
review queue and opening an assigned submission. - Existing completed
Restaurant Operations submissions and their displayed scores. - Reviewer
feedback persistence was tested on a previous assignment.

**Reconfirm before demo** - Student can see active assessments and
submit an answer. - Student can see the correct submission status and
result. - Reviewer can open an assigned manual review, save feedback and
complete the review. - Approved evaluations cannot be edited through an
unintended path. - A student cannot view another student's submission.

### Phase 4 --- Administrator workflows

**Previously tested** - Admin dashboard and summary metrics. -
Assessment and rubric management screens. - Reviewer assignment flow for
a Python Programming submission. - Assignment success message and
reviewer queue visibility. - Admin analytics screen.

**Reconfirm before demo** - Create or edit an assessment and its
question rubric. - Verify total allocated marks equal the assessment
total. - Assign a submission to an eligible reviewer. - Confirm review
completion and approval, including the persisted score and feedback. -
Confirm admin protections, including protection against deactivating the
last active administrator.

### Phase 5 --- AI and analytics issue triage

1.  Reproduce the unrelated-feedback behavior previously observed for
    some questions.
2.  Inspect the retrieved chunks and question/rubric context supplied to
    the evaluator.
3.  Confirm the evaluator returns feedback tied to the current question
    and rubric.
4.  Preserve manual-review fallback when confidence, validation or score
    checks fail.
5.  Recheck analytics percentage formatting and performance summaries.
6.  Add or update focused tests for any fixes.
7.  Rerun the full backend tests and frontend production build.

Do not claim these issues are fixed until the reproduction and retest
pass.

### Phase 6 --- GitHub Actions

**Workflow reviewed locally:** `.github/workflows/ci.yml`.

It defines: - A backend job using Python 3.11, CPU-only PyTorch,
backend/test requirements and `pytest`. - A frontend job using Node.js
22, `npm ci` and `npm run build`. - Push and pull-request triggers for
`main`, plus manual dispatch. - Read-only repository contents
permission.

**Current limitation:** The workflow file is untracked locally, so
GitHub cannot run this version until it is committed and pushed.

**Next actions** 1. Include the workflow and its dependency/test files
in the reviewed commit. 2. Push to GitHub. 3. Open the repository's
Actions page. 4. Confirm both backend tests and frontend build jobs
pass. 5. If a job fails, fix the underlying cause and rerun it.

The inspected tests mostly use mocked database sessions or test
middleware/authentication behavior. A PostgreSQL service container has
not been shown to be necessary by the inspected tests; revisit this if
the GitHub run demonstrates a real database dependency.

### Phase 7 --- Zero-cost deployment

The deployment target is a working public demo without paid APIs, paid
trials, card requirements or billing risk.

**Deployment checklist** - Verify the frontend host and its free-tier
limits. - Verify a backend host and its free-tier limits. - Verify
whether a suitable free PostgreSQL option is available and what its
limits/expiry conditions are. - Confirm the frontend API base URL points
to the deployed backend. - Configure production CORS for the exact
frontend origin. - Set secrets through the host's environment-variable
settings; never commit `.env` files or credentials. - Initialize the
cloud database only after checking the target host, database name and
backup/recovery plan. - Test registration/login, role permissions,
assessment loading, submission, AI/manual review and result display on
the public URLs. - Record the public frontend and backend URLs only
after successful verification.

**Zero-cost guardrail:** Free tiers can change, sleep, impose
storage/compute limits or require payment details. Verify the current
terms before creating resources. Stop if a provider requires a card,
paid trial, billing activation or a commitment that violates the ₹0
constraint. Do not assume a service is permanently free.

### Phase 8 --- Recruiter demo and handover

Prepare the following: 1. A concise project README and architecture
overview. 2. A workflow explanation for student, reviewer and
administrator. 3. A short demo script with test data. 4. A feature list
that distinguishes implemented features from planned work. 5. A
technical explanation of the AI/RAG evaluation pipeline and human-review
fallback. 6. A list of design decisions, security controls and known
limitations. 7. Screenshots or a short walkthrough captured from the
verified running application. 8. A final clean test/build report and
verified public URLs, if deployment succeeds.

**Demo acceptance criteria** - The app opens from the public URL (if
deployed). - Each role can complete its intended workflow. - Assessment
totals, rubric marks and displayed scores are consistent. - AI feedback
is relevant to the question, or the manual-review fallback is clearly
demonstrated. - Reviewer approval and student result visibility work
correctly. - No secrets, personal data or real credentials are exposed
in the demo.

------------------------------------------------------------------------

## 4. Optional learning track --- not a demo blocker

The following topics are valuable for learning production engineering,
but they are **not prerequisites** for the core recruiter demo:

-   CI/CD improvements beyond the current GitHub Actions workflow.
-   Docker image creation and container workflows.
-   Kubernetes fundamentals and deployment practice.
-   AWS services and cloud architecture.

The local machine has previously reported no Docker CLI or WSL
installation and limited virtualization support. Avoid spending time
forcing a local Kubernetes setup. Use a separate learning plan and only
free, no-billing-risk resources.

------------------------------------------------------------------------

## 5. Current next step

**Continue Phase 1 --- Git review.** Review the remaining source changes
and untracked files. Do not stage, commit or push until the exact file
set and staged diff have been checked.

### Progress snapshot

-   [x] Backend regression suite: 121 passed
-   [x] Frontend production build
-   [x] Backend dependency check
-   [x] Local backend and frontend HTTP checks
-   [x] CI workflow content reviewed locally
-   [x] Duplicate recovery copies identified and excluded in root
    `.gitignore`
-   [ ] Complete source and test-file review
-   [ ] Safe commit and push
-   [ ] GitHub Actions run verified
-   [ ] AI feedback and analytics issues retested/fixed
-   [ ] Zero-cost public deployment verified
-   [ ] End-to-end recruiter demo and handover completed

------------------------------------------------------------------------

## 6. Interview explanation

A concise, accurate way to introduce the project:

> "I developed an AI-assisted rubric evaluation platform with a React
> frontend, FastAPI backend and PostgreSQL database. It supports student
> submissions, reviewer assignment and administrator management. The AI
> evaluation workflow uses retrieval and language-model orchestration to
> assess answers against rubric criteria, while validation and
> manual-review paths help keep human oversight in the process. I also
> built automated backend tests and a frontend production build
> workflow. I am completing the GitHub CI verification and validating a
> zero-cost public demo."

Only describe a feature as production-deployed after the live deployment
and its end-to-end workflow have been verified.

------------------------------------------------------------------------

**Project rule:** Preserve working code, avoid unverified claims, keep
deployment at ₹0, and move forward only after each phase has evidence of
completion.
