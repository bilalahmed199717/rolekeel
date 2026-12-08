# Security and privacy

## Where your data is

By default everything about you is stored in one local workspace folder outside the repository (`~/.rolekeel`).
Selected information leaves your computer only when you use a remote model, as described below. Rolekeel
refuses to create a personal workspace inside its own source tree. It stores no passwords and no API keys.

## What leaves your computer

| Command | Network | What is sent |
|---|---|---|
| everything except those below | none | nothing |
| `mail --imap` | the mail server you name, over TLS | your sign-in; the inbox is opened read-only |
| `fetch`, `verify`, `daily` | the public sources you typed or listed (a `file` source uses no network) | the board name, search tag or feed address, and a vacancy's public number |
| `ask` | your model server (local by default) | experience, skills, qualifications, languages, work authorisation, sponsorship needs, job and search preferences, your country of residence, your regions, and the vacancy |

A non-local model address is refused without `--allow-remote`. Redirects from a model server are not followed.
Prompts you paste into a chat assistant (`prompt`) go wherever you paste them, under that provider's terms.
Those facts (skills, languages, work authorisation) can still identify you.

## The app, mail and scheduling

- The window talks to a server on `127.0.0.1` only. Data requests need a secret made at each start; other hosts and
  origins are refused, and pages run no external or inline script. Another program running under your account can
  read your workspace files anyway; this protects against web pages, not against such a program.
- E-mail is matched against fixed phrases. Nothing is stored, sent, marked or deleted, and no link is followed. Use an
  app password where your provider offers one.
- `schedule install` creates one task for your account that reads your sources and writes a report.

## What the safeguards are, and are not

- Rolekeel has no code that submits an application or sends a message.
- `approve` needs an interactive terminal and the exact digest line. This stops pipes and ordinary agent shells, but a
  program that creates its own pseudo-terminal can type the line (our own test does). It is not proof that a person
  approved.
- Model replies are parsed against a fixed schema and cannot change a decision.

These are guard rails against mistakes and over-eager assistants. They are **not** a sandbox: a program or agent
with write access to your workspace can edit the files, including the approval ledger. Give agents only the access
you are comfortable with, and read what you approve.

Vacancy text is untrusted. The prompt marks it as data, but no model reliably ignores instructions hidden in text.

## Reporting a problem

Use GitHub's private vulnerability reporting on this repository (Security tab). Do not put personal data, real
documents or keys in an issue.
