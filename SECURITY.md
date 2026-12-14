# Security and privacy

## Where your data is

By default everything about you is stored in one local workspace folder outside the repository (`~/.rolekeel`).
Selected information leaves your computer when you ask Rolekeel to use the network, as listed below. Rolekeel
refuses to create a personal workspace inside its own source tree. It stores no passwords and no API keys. The app's settings (and small request-timing files) are in
`%APPDATA%\Rolekeel`, and its log and window profile in `%LOCALAPPDATA%\Rolekeel`. There is no telemetry and no update
check. The window is Microsoft Edge WebView2, whose own behaviour is Microsoft's and is not covered here.

## What leaves your computer

| Command (and the same action in the window) | Network | What is sent |
|---|---|---|
| everything except those below | none | nothing |
| `mail --imap` | the mail server you name, over TLS | your sign-in; the inbox is opened read-only |
| `fetch`, `verify`, `daily` | the public sources you typed or listed (a `file` source uses no network) | the board name, search words or feed address, a vacancy's public number, for Himalayas your search countries, including where you live and may work; some hosts are also asked for `robots.txt` |
| `find-boards`, `add-boards` | Greenhouse, Lever, Ashby, Personio | variants of the employer names you typed or took from your history |
| finding a careers page, `posting --url` (import by address) | the site you name | a request for `robots.txt` and, if it allows, the page; the same again for each address it redirects to |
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
- Approving in the window needs the window's secret and its own origin, the digest of the package that was shown, an
  answer to every open question and the typed word, and on Windows a native yes/no box that a web request cannot click.
  The window cannot check that a person is at the keyboard the way a terminal can: a program on your computer that holds
  the secret can send the same request, and only the Windows box then stands in its way (on other systems nothing does). A program running as you could also
  click that box.
  The ledger records whether an approval came from the window or a terminal.
- `approve` needs an interactive terminal and the exact digest line. This stops pipes and ordinary agent shells, but a
  program that creates its own pseudo-terminal can type the line (our own test does). It is not proof that a person
  approved.
- Model replies are parsed against a fixed schema and cannot change a decision.

These are guard rails against mistakes and over-eager assistants. They are **not** a sandbox: a program or agent
with write access to your workspace can edit the files, including the approval ledger. Give agents only the access
you are comfortable with, and read what you approve.

Vacancy text is untrusted. The prompt marks it as data, but no model reliably ignores instructions hidden in text.

## Reporting a problem

Use GitHub's private vulnerability reporting on this repository (Security tab, "Report a vulnerability"). Do not put
personal data, real documents or keys in an issue, and do not open a public issue for a security problem. Public
issues that describe one may be edited or removed so that users are not exposed.

Please include: the version (`rolekeel --version`), what you did, what happened, what you think the impact is, and a
fictional-data way to reproduce it. If the report needs a real key or document, describe the shape instead.

### What to expect

This project has one maintainer and no paid support, so there is no guaranteed response time. What the maintainer aims
for: an acknowledgement within 7 days, an assessment within 14 days, and a fix or a stated decision within 90 days,
sooner for anything that exposes personal data. A report is kept private until a fix is released or 90 days have passed,
and you are credited if you wish. There is no bounty.

### What counts

In scope: this repository's code, the local window and its server, the installer, the way workspace files are written
and read, and the safeguards described above failing against the threats they claim to stop (for example a web page
approving an application, or personal data leaving the computer without `--allow-remote`).

Out of scope: a program that already runs as the same user and edits the workspace (stated above as not covered),
problems in a model provider or job site, social engineering, and denial of service against your own computer.

### Good-faith research

Test only on your own computer and your own data. Do not access other people's data, do not test against the job sites
that Rolekeel reads, and stop at proof. Research that follows this will not be met with a complaint by the maintainer.
This is a statement of intent by one person, not a legal safe harbour for you.

### Leaked data in the repository

If you find personal data, a key or a token in the repository or its history, report it through the same private route.
Do not copy it, and do not repost it.
