# Contributing

Thanks for looking at rightofreply. This is a single-operator MVP, so the
contribution surface is deliberately small — but bug reports, security
reports, and small focused fixes are welcome.

## Reporting bugs

Open a GitHub issue with: what you ran, what you expected, what happened.
Include the relevant CLI command or API request and the error's `code` from
the shared error shape.

## Security issues

**Do not open a public issue for a security problem.** The security model is
documented in the README (perimeter + pipeline defences, OWASP LLM Top 10
mapping); if you find something outside those stated limitations, use
[GitHub private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/private-vulnerability-reporting)
on this repository.

## Pull requests

- Branch-and-PR only — no direct pushes to `main`.
- Conventional commits, small and focused (`feat:`, `fix:`, `docs:`, …).
- Every behavioural change ships with its tests: the CI gate runs ruff,
  strict mypy, pytest against real Postgres+pgvector, and a byte-identical
  corpus drift check. All four must pass.
- The API surface is a fixed vocabulary (routes, error shapes, refusal
  states) — changes there should argue for the change in the PR description.

## Setup

The README's five-minute keyless tour is the fastest way to a working
checkout: Postgres+pgvector and Python only, no API keys. Development uses
the same test suite CI runs; see the README's Development section.

## Design decisions

The `docs/research/` notes record the primary-source research behind
decisions (embedding model choice, injection defences, ingestion terms).
The reasoning is in the notes; argue from them rather than re-litigating
settled choices.
