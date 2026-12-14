# Maintaining Rolekeel with minimal administration

For the owner. One person, no paid tools, nothing automatic that merges, approves or publishes. This page is the
routine; the files it refers to are the tools.

## What the automation does and does not do

[`.github/workflows/pull-request-checks.yml`](../.github/workflows/pull-request-checks.yml) runs on every pull request
(trigger `pull_request`, never `pull_request_target`). Jobs: tests on Python 3.11 and 3.14 (Linux and Windows), the privacy
scan, a gate for new dependencies/binaries/vendored code plus a licence allowlist for the installed dependencies, a secret scan of added lines, and a check that the contributor
statement is present. Permissions are `contents: read`, no secrets, actions pinned by commit hash, the pull request text
is passed through environment variables only.

It does **not** merge, approve, label, comment or deploy. It also cannot protect itself: a pull request may change
the workflow file it runs under, so a green result means "the checks the pull request chose passed". The control is
that you read every diff (especially `.github/`, which `CODEOWNERS` marks). `cla-statement` checks out the base branch
so the pull request cannot weaken that one check.

[`ci.yml`](../.github/workflows/ci.yml) runs the tests on Windows, Linux and macOS for every push to `main`, and by hand
on any branch.

## Maintenance mode (from 0.2.0)

No scheduled feature work. Development happens only when the owner starts it, from problems met in real use, mainly serious
security problems, risks of losing data and essential compatibility. Improvements may be published occasionally when useful.

## Making a fix release

1. Branch from `main` into a short-lived branch (`work/...` or `docs/...`). Releases are tags; `main` moves only forward.
2. Run the tests locally, push the branch and run **Tests** on it from the Actions tab.
3. Fast-forward `main` to the branch once every job is green, then delete the branch.
4. A release is a new tag and GitHub release; an existing tag or release asset is never moved or replaced.

`dev/v0.2.0` is the old development branch. It stays where it is as history and is not used for new work.

## Settings only you can switch on (GitHub, repository Settings)

Names of options change; verify in the interface. None costs money for a public repository (as GitHub's plans stood when
this was written; check).

**Branches, rulesets.** Set on `main` today: force pushes and deletions are blocked, also for administrators. The stricter
settings below are for when outside contributions open:
- Require a pull request before merging, with **1 approval**, **require review from Code Owners**, dismiss stale approvals.
- Require status checks: `Tests (Python 3.11, ubuntu-latest)`, `Tests (Python 3.14, ubuntu-latest)`,
  `Tests (Python 3.11, windows-latest)`, `Tests (Python 3.14, windows-latest)`, `Privacy scan`,
  `Dependency licences and file gate`, `Secret scan of added lines`, `Contributor statement present`. Require branches to be up to date.
- Require conversation resolution. Block force pushes and deletions. Include administrators if you want to be forced to
  use pull requests yourself (you can switch it off for emergencies).
- Do **not** enable merge queue or auto-merge.

**Actions:**
- General: allow only actions you need; "Fork pull request workflows from outside collaborators": **Require approval for all
  outside collaborators**.
- Workflow permissions: **Read repository contents** only; leave "Allow GitHub Actions to create and approve pull
  requests" **off**.
- Repository setting "Allow auto-merge": **off**.

**Security:** Private vulnerability reporting: **on** (SECURITY.md and the issue template links depend on it). Dependabot
alerts: on (there are no runtime dependencies today, so it will rarely speak). Secret scanning and push protection: on. Two-factor authentication on your account;
prefer a passkey or security key.

**Issues and discussions:** keep "Issues" on; Discussions are on since 2026-12-13 (a welcome post is pinned; they take more moderation, so answer when you can and promise no speed). Consider the
"limit interactions" setting if a thread gets out of hand.

Keep the repository **public** for the pull-request model to work as described: private repositories use paid Actions minutes
and do not accept outside pull requests without invitation.

## Reviewing a pull request (checklist)

1. **Is it wanted?** An issue or a reason exists; it fits the aims in README and LIMITATIONS; it is small enough to read.
2. **Statement:** the contributor statement is present with the current CLA version, a name, and an honest AI-assistance
   line. First-time contributor: note their GitHub user name and the pull request number in your own record.
3. **Provenance:** does it look written by the contributor? Look for copied licence headers, unfamiliar style blocks,
   code that does not match the task. If unsure, ask where it came from. Employer or school origin: ask (CLA section 7).
4. **Files:** `.github/`, `scripts/`, `pyproject.toml`, installer files and anything binary are read line by line.
   New network calls, new places data is written, new subprocess use, new dependencies: stop and think.
5. **Safeguards:** no submission, sending, consent or contact on the user's behalf; no model call in deterministic parts;
   no telemetry; approval code unchanged unless that is the point.
6. **Data:** fictional only; run `python -I scripts/privacy_scan.py` yourself; look at images and fixtures by eye.
7. **Sources and terms:** a new job source has its page and date in SOURCES.md and fits tiers A or B (CONTRIBUTING rule 6).
8. **Tests and docs** change with the code. Read the tests, not only the result.
9. **Merge by squash** with a message you wrote, and thank the contributor. Contributor authorship stays visible in the
   commit (use `Co-authored-by` if you squash and rewrite).

## What not to merge

- Anything without the contributor statement, or from a contributor who says they cannot grant the rights (employer,
  school, client).
- Copied or generated code with an unclear origin, third-party code under an incompatible licence, any vendored code
  without a licence file and a record in `docs/legal/ASSESSMENT.md`.
- Fonts, icons, images, datasets or binaries from elsewhere; installers; anything that needs a licence key, activation,
  an account, telemetry or payment.
- Features that submit, send, consent or contact for the user; weakened or bypassed approvals.
- Changes to `LICENSE`, `LICENSING.md`, `CLA.md`, `SECURITY.md`, `NOTICE`-type files by anyone but you.
- A source that forbids third-party programs, requires a login, or that robots.txt refuses.
- Pull requests that need constant explanation. Closing politely is a fine outcome.

## Labels (keep it to these)

`bug`, `enhancement`, `sources`, `licence`, `needs-triage`, `needs-info`, `good first issue`, `help wanted`,
`wontfix`, `duplicate`, `security-private` (never used on a public issue; only to mark that it moved to the private route).

## Response times (what you promise, and no more)

Write this in the open so nobody waits on a promise you did not make: "one maintainer, best effort". Suggested private
targets: new issue or pull request seen within 7 days; security reports acknowledged within 7 days (SECURITY.md); issues
with no answer from the reporter after 30 days get `needs-info` and are closed after 30 more. Stale feature requests may
be closed without notice. A holiday note in the README is enough.

## Routine

- **Weekly (15 minutes):** open pull requests and issues; the Security tab; the open pull requests that touch `.github/`.
- **Monthly:** run `python -m unittest discover -s tests`, `python -I scripts/privacy_scan.py`, check `docs/SOURCES.md` for
  changed terms of one or two sources, check GitHub's setting list above still reads as written. The workflow pins its actions by commit hash (checkout v7.0.1, setup-python v6.3.0 when written): look at their release pages once or twice a year and update the hashes by hand in a pull request you review.
- **At each release:** `LICENSE`, `LICENSING.md`, `NOTICE`-type files and `scripts/windows/licences` are consistent with
  what is shipped (assessment section 6); CHANGELOG states licence changes; tag the commit.
- **Yearly:** read `docs/legal/ASSESSMENT.md` again; the EU regimes it describes change on fixed dates.

## When something goes wrong

- **A secret or personal data was merged:** treat it as public and leaked; revoke the secret; remove from history only
  with care (a rewritten public history breaks contributors and does not remove copies), and note it privately.
- **A contributor withdraws or disputes a contribution:** do not argue in public. Check CLA.md and the pull request
  record, take advice if rights are in doubt, and replace the code with a clean-room rewrite if necessary.
- **A licence complaint arrives:** [LICENCE-VIOLATIONS.md](LICENCE-VIOLATIONS.md) describes the reverse case; for a
  complaint against Rolekeel, check the claim against section 4 and 6 of the assessment, answer politely and, if
  rights in a third party's work are claimed, take paid advice before replying in substance.
- **Burnout:** state in the README that the project is on pause. That is a legitimate maintenance state.
