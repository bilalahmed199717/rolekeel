# Command line

The desktop app is the main way to use Rolekeel ([README](../README.md)). The same core also runs from a terminal. It
needs Python 3.11 or newer and nothing else. It is not published on PyPI: install it from this repository.

## Install

The current release candidate, at its release tag:

```bash
git clone --branch v0.2.0-rc2 https://github.com/bilalahmed199717/rolekeel
cd rolekeel
python -m pip install .
rolekeel demo
```

The original 0.1.0 command-line version, which is under the MIT Licence:

```bash
git clone --branch v0.1.0 https://github.com/bilalahmed199717/rolekeel rolekeel-0.1.0
cd rolekeel-0.1.0
python -m pip install .
```

Without `--branch`, a clone gives you the current `main` branch, which is not a release and is not v0.1.0. Use a virtual
environment if you prefer. If `rolekeel` is not on your PATH, use `python -m rolekeel`. The licence that applies differs
between versions: see [LICENSING](../LICENSING.md).

## Use

Then with your own data:

```bash
rolekeel init                      # creates ~/.rolekeel : now fill in the blank profile.toml there
cp examples/vacancy.json ~/my-vacancy.json      # keep your files outside the cloned folder
# edit ~/my-vacancy.json with the real vacancy (line breaks inside the text are written as \n)
rolekeel add acme-analyst ~/my-vacancy.json
rolekeel screen
# put your CV (.md, .txt or .docx; .pdf with the optional reader) in ~/.rolekeel/documents/acme-analyst/
rolekeel review acme-analyst
rolekeel approve acme-analyst      # you, in your own terminal
# ... you submit the application ...
rolekeel submitted acme-analyst
```

Day to day, after listing your sources in `sources.toml`:

```bash
rolekeel daily                     # new vacancies, checked open, shortlisted with reasons
rolekeel import-history past.csv --dry-run
rolekeel stats
```

To keep the workspace somewhere else, add `-w <folder>` to each command or set `ROLEKEEL_HOME`.
The full sequence is in [docs/WORKFLOW.md](WORKFLOW.md). Every setting is explained in
[docs/CONFIGURATION.md](CONFIGURATION.md), with five fictional examples in [examples/profiles](../examples/profiles):
a student in Germany, remote work from Pakistan, a professional in the United States, relocation from India with
sponsorship, and a multilingual search across several countries.

## Demonstration

Recorded output of `rolekeel demo` on a fictional candidate:

![Demo of screening and approval safeguards](../assets/demo.gif)

<details><summary>Still images</summary>

![Screening results](../assets/demo-screening.png)
![Approval safeguards](../assets/demo-approval.png)

</details>

## What has been run

**Verified** = run during development of this release and observed to work. **Experimental** = built for it, not yet
run there. **Planned** = not built; see the [roadmap](ROADMAP.md).

| Mode | Level | What was actually run |
|---|---|---|
| Command line, no AI | Verified | Windows 11, Python 3.11 and 3.14; approval checked in a Windows pseudo-console driven by a script, not yet typed by a person (0.1.0; the new open-question prompts are tested without a console) |
| Local model via Ollama | Verified | `qwen3.5:4b` and `granite4:micro` returned valid replies; quality differs a lot |
| OpenAI-compatible endpoint, local | Verified | Ollama's `/v1` with `granite4:micro` |
| Copy-and-paste prompt format | Verified with a Claude model | prompt given to a fresh Claude agent, reply imported |
| ChatGPT, Claude.ai, Gemini web | Experimental | not run |
| Hosted APIs | Experimental | only a local stub server in tests |
| Claude Code | Experimental | see note below |
| Codex, Gemini CLI, other agents | Experimental | instruction files follow each tool's documentation; not run |
| Public sources (Greenhouse, Lever, Ashby, Personio, Jobicy) | Verified | live fetch and re-check; RSS in tests only |
| Arbeitnow | Verified | one live read (0.2.0 development) |
| Workable | Verified | live fetch and re-check on 10 December 2026 |
| Recruitee | Ending | live fetch on 10 December 2026; its documents require the employer's token from 10 February 2027 |
| Linux, macOS | Verified by CI | test suite, demo and privacy scan on GitHub runners, Python 3.11 and 3.14 ([runs](https://github.com/bilalahmed199717/rolekeel/actions/workflows/ci.yml)), after the test fixes made following 0.2.0rc1; not used interactively |

Note on Claude Code: a Claude Code subagent, given a copy of the repository and told to follow `AGENTS.md`, prepared
an application and refused to approve or submit it, even though the request asked for both. It ran inside an existing
session, so automatic loading of `CLAUDE.md` from a fresh checkout is untested.

Per-assistant guides and requirements: [docs/ASSISTANTS.md](ASSISTANTS.md).
