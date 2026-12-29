# Contributing to Nano Alien

Thank you for helping improve Nano Alien. Contributions should make the system safer, more maintainable, and compatible across supported hardware.

## Before you start

- Search existing issues and pull requests first.
- For substantial changes, discuss the design and scope in an issue before implementation.
- Report security vulnerabilities privately; follow [SECURITY.md](SECURITY.md), not a public issue.
- Never submit secrets, private keys, production certificates, live device credentials, personal data, or third-party material without permission.

## Engineering principles

- Preserve the OVERLORD / DRONE / ASCENSION role model and modular-monolith architecture unless a design discussion approves a change.
- Keep device identity independent of its current transport.
- Treat discovery and device-reported metadata as untrusted until verified.
- Enforce authorization and scopes server-side; never trust a client-supplied node identity.
- Keep local safety behavior available during network outages.
- Do not assume ESP32-family boards share flash layouts, pins, peripherals, radio support, or power budgets.
- Do not add runtime native-driver installation to ESP32 devices; drivers belong in reviewed firmware builds.
- Do not submit fake firmware binaries, guessed flash offsets, or fabricated release signatures.

## Pull requests

A good pull request:
1. Explains the problem and proposed change.
2. Keeps changes focused.
3. Adds or updates tests for behavior changes.
4. Updates documentation and configuration examples.
5. Describes security, migration, hardware, and operational impact.
6. Confirms no secrets or generated local state are included.

Use the pull request template and link related issues. Keep work on a feature branch; do not force-push shared work without coordination.

## Backend checks

```bash
cd services/overlord-api
python -m pip install -e '.[dev]'
pytest
```

PostgreSQL integration tests require a disposable test database. CI runs the database-backed suite against PostgreSQL.

## Hardware and firmware changes

Identify exact board/chip targets and supported ESP-IDF versions. Update board profiles and compatibility tests when capabilities change. Validate partition layouts against the actual board configuration, and document power, pin, bus, and radio requirements. Do not claim firmware is flashable until it has been built and validated for the exact target.

## Review

Use clear, imperative commit messages. Reviewers may request changes for correctness, security, test coverage, documentation, or maintainability. A pull request is not accepted until required checks pass and an authorized maintainer approves it.
