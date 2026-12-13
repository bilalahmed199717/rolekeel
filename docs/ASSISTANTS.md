# Using Rolekeel with an AI assistant

AI is optional. Screening, duplicate detection, checks, approval and tracking work without it.

## What each way of using it needs

| Way | Coding agent | Model server | API key | Network | Cost |
|---|---|---|---|---|---|
| Command line only | no | no | no | no | free |
| Chat assistant, copy and paste | no | no | no | in your browser | your existing plan or free tier |
| Local model | no | Ollama or similar | no | no | free |
| Hosted API | no | no | yes | yes | provider's price |
| Coding agent | yes | no | per that tool | per that tool | that tool's price |

No mode needs browser automation. Rolekeel never uses job-site accounts, and reads e-mail only if you set that up, read-only.

Support levels are defined in the [command-line document](COMMAND_LINE.md#what-has-been-run).

## ChatGPT, Claude, Gemini or any chat assistant

```bash
rolekeel prompt <vacancy-id>            # prints the prompt and saves it in prompts/
# paste it into the assistant, save its JSON reply as reply.json
rolekeel import <vacancy-id> reply.json
```

The prompt contains your experience, skills, qualifications, languages, work authorisation, sponsorship needs, job
and search preferences, country of residence and regions, plus the
vacancy. Your name, contact details and anything else in `profile.toml` stay on your computer. A reply with extra, missing or
wrongly typed fields is rejected.

## Local model (Ollama)

```bash
ollama pull <model>
rolekeel ask <vacancy-id> --model <model>
```

Small models make mistakes: in testing one rated an obvious match "weak" and listed gaps the vacancy never asked
for. Treat the answer as a second opinion.

## OpenAI-compatible endpoint

```bash
# local server (LM Studio, llama.cpp, vLLM, Ollama's /v1)
rolekeel ask <vacancy-id> --provider openai --base-url http://127.0.0.1:1234/v1 --model <model>

# hosted: set ROLEKEEL_API_KEY in your environment first
rolekeel ask <vacancy-id> --provider openai --base-url https://<provider>/v1 --model <model> --allow-remote
```

`--allow-remote` means you accept that your profile facts leave your computer and that you may be billed. No hosted
provider has been tested.

## Coding agents

All agents get the same instructions: [AGENTS.md](../AGENTS.md).

| Agent | How it finds them |
|---|---|
| Codex | reads `AGENTS.md` |
| Claude Code | `CLAUDE.md` imports `AGENTS.md` |
| Gemini CLI | `GEMINI.md` imports `AGENTS.md` |
| Others | point them at `AGENTS.md` |

Open the repository in the agent, keep your workspace outside it, and ask for example: *"Screen my vacancies in
~/.rolekeel and prepare the package for data-analyst-lumen."* The agent should stop at approval. An agent has file
access, so these instructions are a request, not an enforcement: see [SECURITY.md](../SECURITY.md).

## Optional integration: public job boards

```bash
rolekeel fetch greenhouse <board-name> --match analyst
rolekeel fetch lever <board-name>
```

No key or account. The board name is the one in the company's careers URL. Boards often omit the country, so add
`"country"` to the saved vacancy before screening. Check a board's terms before using it regularly.
