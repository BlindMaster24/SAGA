# Security policy

SAGA Desktop is a community Telegram Desktop client. Please help us protect users, profiles, and signing infrastructure.

## Reporting a vulnerability

**Do not open a public issue for security problems.** Never include API keys, tokens, signing keys, session data, private messages, phone numbers, or unredacted logs.

1. Prefer GitHub **Private vulnerability reporting** via the [Security tab](https://github.com/BlindMaster24/SAGA/security) or [new advisory form](https://github.com/BlindMaster24/SAGA/security/advisories/new).
2. Otherwise contact the maintainer privately through GitHub ([@BlindMaster24](https://github.com/BlindMaster24)) and share only the minimum needed to establish a secure channel.

Include the affected version/platform, impact, reproduction steps, and a proof of concept when safe. Allow reasonable time for triage and a fix before public disclosure.

## Supported versions

Security fixes target the latest `dev` and the latest published release. Older builds may receive a fix only when the issue affects a supported update path.

## In scope

- Client memory safety, privilege or permission bypasses, local data exposure, and unsafe profile/archive/update parsing.
- Update verification and signing flows in the `.github/ci` and updater code.
- CI workflows that could expose secrets or allow unauthorized releases.

## Out of scope

- Issues in official Telegram services or Telegram Desktop upstream code that also affect upstream without a SAGA-specific impact; report those to their maintainers, though we still want to know if the bundled fork is affected.
- Social engineering, denial of service requiring physical access, or reports without a reproducible security impact.

## Signing keys and secrets

The stable update signing key belongs only in the protected environment secret `SLEEPYGRAM_UPDATE_STABLE_KEY_PEM` in the `sleepygram-release` environment. Release configuration and rotation steps are documented in [docs/releasing.md](../docs/releasing.md) and [docs/signed-updates.md](../docs/signed-updates.md).