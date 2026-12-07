# Coursework evidence

Use these headings to organise your own results and explanations. Replace
bracketed prompts and remove unused prompts. Supplied headings are permitted
reuse; the evidence and explanation must be your own. Refer to short saved
logs rather than pasting entire CI logs.

Staff will not open your private GitHub repository. Save PR pages and CI
runs as PDFs or screenshots, with short log excerpts, in `evidence/` and
give their paths below alongside the URLs.

Complete and commit this file with your other documentation before the final
release checks. Record the final release hash, CI run and fresh-checkout outcome
in the separately submitted `SUBMISSION.txt`, outside the repository, and
submit the final CI run as a separate PDF or screenshot.

## 1. Starting point and Git review

- Starting commit: bc7f93c076a37e5e0fb76efd0a81dbf8ee7d4201
- Reused lab files, tests and examples: `calculator.py`, `test_calculator.py`, `check.sh`, `run.sh`
- Feature branch and PR: add-modulo-operator, https:⁄⁄github.com⁄sednoids⁄Calculator⁄pull⁄3, https:⁄⁄github.com⁄sednoids⁄Calculator⁄pull⁄3.pdf in evidence/
- Self-review: Ensured that all tests passed (new included) by running the check.sh script, changes were successfully merged. 

## 2. Test failure, diagnosis and fix

Plan this before fixing the chosen missing requirement or defect. An initially
missing feature is acceptable; retain the test in the final suite.

- Requirement and retained test: [R number, test file/function]
- Expected result and actual failure: [your explanation]
- Before/fix commits: [hashes]
- Failing/passing local runs: [commands, outcomes and saved log paths]
- Failing/passing CI runs: [URLs, matching commit hashes and saved files in evidence/]
- CI diagnosis: [event, runner, job, failed step and useful log message]
- Cause and implementation fix: [explain what changed and why]

## 3. Repeatable checks and local hook

- Common check script: /Calculator/check.sh
- Prerequisites and hook installation: Refer to `REAMDE.md`
- Blocked commit attempt: Refer to `evidence/git_hook_assertion_error.png`, `evidence/git_hook_commit_before_invalid_test.png`, `evidence/git_hook_blocked_commit.png` `evidence/git_hook_blocked_comit.png`, `evidence/git_hook_fix_passed_tests.png`. The tests failing will keep us from commiting and pushing as everything is up to date thanks to the Git hook. The reason why no push can be made when we fix the changes the moment the tests pass is because everything is up-to-date. 
- Permitted commit after the fix: Refer to evidence/successful_commit_attempt_git_hook.png
- Hook limitations and independent CI checks: Hooks can easily be bypassed by passing the option `--no-verify` to the `git commit` command, hence why CI checks are needed to verify that no tests have failed before pushing/merging changes in `main`.
The hook may use the same failure case as section 2 or another case. A blocked
commit attempt has no new commit hash; identify its base commit and changes.

## 4. Native and container batch runs

- Native normal/mixed runs: `python3 batch_runner.py data/normal.csv results.csv`, `python3 batch_runner.py data/mixed.csv mixed-results.csv`, `results.csv` and `mixed-results.csv` contains the outputs of the processed calculations.
- Container build/run commands and image tag: Refer to `README.md`
- Input/output transfer: [how files enter and leave the container]
- Mixed-run interpretation: Mixed runs contain normal data and erroneous data, after the latter command aforementioned is ran, the number of successful and unsuccessful checks will be output.
- Python version and Docker environment: Python 3.15.2, Docker (podman) 6.2.1, Fedora Linux 45

## 5. Container checks in CI during development

- Checked-out source commit and CI run: [hash, URL and saved file in evidence/]
- Test gate, image build and smoke-test outcomes: [steps and results]
- Smoke fixture and expected-output check: [paths and what is asserted]
- Failure handling: [why failed tests stop the build and wrong output fails CI]

## 6. Reproduction notes

- Checkout tested during development: [commit]
- Documented setup and commands tried: [README reference]
- Outcome and any limitations: [your results]

The final fresh checkout must test the declared release commit. Record its
outcome in `SUBMISSION.txt` after the documentation is committed, CI passes
and the final commit is tagged. Do not create another commit just to insert
that commit's own hash or CI-run URL into this file.
