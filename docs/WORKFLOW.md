# The Rolekeel workflow

This is the canonical specification. People, coding agents and chat assistants all follow it; the CLI enforces the
parts that matter.

```text
daily (or add / fetch) ──> shortlist ──> screen ──> prepare documents ──> review
                                                                            │
          stats <── status <── submitted <── you submit <── approve (you) ──┘
```

| Step | Command | Who | Rule |
|---|---|---|---|
| 1. Set up | `init`, `import-history` | you | The workspace is private and outside the repository. Put only verified facts in it. |
| 2. Discover | `daily`, `fetch`, `add` | you or agent | A vacancy needs company, title and description. |
| 3. Choose | `shortlist`, `screen`, `verify`, `dismiss` | rules | `BLOCKED`, `REVIEW` or `ELIGIBLE`, history, and whether it is still open. No model involved. |
| 4. Advice | `prompt` + `import`, or `ask` | optional model | Advice and a quoted checklist only. |
| 5. Prepare | edit `documents/<id>/`, `facts <id>` | you, with help | Nothing invented. |
| 6. Review | `review` | anyone | Shows checks, blockers, open questions and the package digest. |
| 7. Approve | `approve` | **you only** | In the window: read the documents, answer each open question, type APPROVE, confirm. At a terminal: answer and type the line with the digest. |
| 8. Submit | outside Rolekeel | **you only** | Rolekeel cannot submit or send anything. |
| 9. Record | `submitted` | you | Needs an unused approval for the unchanged package. Once per vacancy. |
| 10. Follow | `status`, `tracker`, `stats` | you | Only record outcomes you actually know. |

## What stops a package

- screening says `BLOCKED`
- history says `ALREADY_APPLIED` or `PREVIOUSLY_REJECTED`
- no non-empty document; a damaged or password-protected one; a contact detail that differs from your profile; an
  unfinished placeholder; a `never_claim` term or a fact marked inferred or unsupported
- `profile.toml` is not filled in, or still describes a fictional person
- the tracker cannot be read

## What you must answer before approving

Each `REVIEW` reason, a possible earlier application, a document nobody could read, and a vacancy recorded as closed.
Your answers are stored with the approval, and a change to any question needs a new approval.

## Files

Vacancy (`vacancies/<id>.json`):

```json
{
  "company": "Example Co", "title": "Data Analyst", "description": "…",
  "location": "Nairobi", "country": "KE", "arrangement": "hybrid", "employment_type": "full-time",
  "url": "https://…", "requisition_id": "", "required_skills": ["SQL"]
}
```

Only `company`, `title` and `description` are required. All fields, the profile format and how each decision is made
are in [CONFIGURATION.md](CONFIGURATION.md). Without `country` or `remote_countries`, eligibility stays `REVIEW`.
