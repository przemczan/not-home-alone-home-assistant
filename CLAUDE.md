# NotHomeAlone for Home Assistant

A Home Assistant integration for [NotHomeAlone](docs/spec.md), a self-hosted family
hub. What it is and why is in the [docs](docs/README.md). Read the file for the part
you work on before you change it. What comes next is in the
[build plan](docs/build-plan.md).

## Rules

- **The spec comes first.** A change of behaviour changes its doc in the same commit.
  A change of a decision is a new file in `docs/decisions/`.
- **Server shapes come from NotHomeAlone's `packages/contracts`,** never from memory.
  What is missing there goes in the docs' open questions and isn't worked around.
- **The package that talks to the server imports nothing from Home Assistant.**
- The token, positions and personal details never reach a log or diagnostics.
- Every text is in English and Polish.

## Commits

[Conventional Commits](https://www.conventionalcommits.org), as in NotHomeAlone:
`feat: …`, `fix: …`, `docs: …`, `chore: …`, with the scope only when it helps. The
first line says what changed for the family or the developer. The body says why.
Changing the manifest's version makes a release
([how](docs/checks-and-releases.md#making-a-release)).
