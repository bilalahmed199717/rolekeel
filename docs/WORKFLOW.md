# The Rolekeel workflow

This is the canonical specification. People, coding agents and chat assistants all follow it; the CLI enforces the
parts that matter.

```text
add / fetch ──> screen ──> (optional AI advice) ──> prepare documents ──> review
                                                                            │
                       status  <──  submitted  <── you submit  <── approve (you)
```

| Step | Command | Who | Rule |
|---|---|---|---|
| 1. Set up | `init` | you | The workspace is private and outside the repository. Put only verified facts in `profile.toml`. |
| 2. Collect | `add`, `fetch` | you or agent | A vacancy needs company, title and description. |
| 3. Screen | `screen`, `list` | rules | `BLOCKED`, `REVIEW` or `ELIGIBLE`, plus a history check. No model involved. |
| 4. Advice | `prompt` + `import`, or `ask` | optional model | Advice only. Fixed JSON format; unknown fields are rejected. |
| 5. Prepare | edit `documents/<id>/` | you, with help | Nothing invented. Text files are checked; PDF and DOCX are not. |
| 6. Review | `review` | anyone | Shows checks, blockers and the package digest. |
| 7. Approve | `approve` | **you only** | Interactive terminal; you type the line containing the digest. |
| 8. Submit | outside Rolekeel | **you only** | Rolekeel cannot submit or send anything. |
| 9. Record | `submitted` | you | Needs an unused approval for the unchanged package. Once per vacancy. |
| 10. Follow | `status`, `tracker` | you | Only record outcomes you actually know. |

## What stops a package

- screening says `BLOCKED`
- history says `ALREADY_APPLIED` or `PREVIOUSLY_REJECTED`
- no non-empty document, one that is not UTF-8, a contact detail that differs from your profile, an unfinished
  placeholder, or a `never_claim` term
- `profile.toml` is not filled in, or still describes a fictional person
- the tracker cannot be read

`REVIEW` does not stop a package: it lists what you should check before approving.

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
