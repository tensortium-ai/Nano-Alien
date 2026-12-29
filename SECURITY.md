# Security Policy

Security is foundational to Nano Alien because the system manages connected devices, credentials, and remote operations.

## Scope

The project is under active development. Reports are welcome for the default branch and actively maintained implementation branches. There is currently no production support commitment or guaranteed response-time SLA.

In-scope areas include device enrollment and proof-of-possession; authentication, authorization, scopes, credential rotation and revocation; API access controls, rate limits and audit logging; firmware integrity, signing, OTA and rollback; deployment configuration and secrets handling.

## Reporting a vulnerability

**Do not report exploitable vulnerabilities in public GitHub issues or pull requests.**

Use GitHub's private vulnerability reporting feature for this repository if it is available. If private reporting is unavailable, contact the repository owner through the contact method on the GitHub organization profile and request a private reporting channel. Do not post exploit details publicly.

Include, where possible:
- A concise description and affected component or commit.
- Impact and realistic attack prerequisites.
- Reproduction steps or a proof of concept using test data only.
- Suggested mitigation, if known.

Do not access, modify, or exfiltrate others' data; disrupt services; or continue testing after encountering real credentials or personal data.

## Response and disclosure

Maintainers will acknowledge reports when practicable, assess severity and affected versions, and coordinate remediation and disclosure with the reporter. Timelines depend on maintainer availability and issue complexity. Please allow reasonable time for remediation before public disclosure.

## Contributor security expectations

- Never commit secrets, signing keys, private keys, production certificates, or live credentials.
- Store credential digests where supported and disclose one-time secrets only at issuance.
- Require explicit authorization for administrative operations.
- Treat discovery, device metadata, and client-provided identifiers as untrusted.
- Use TLS for remote production traffic and disable development-only anonymous services before deployment.
- Validate firmware signatures, artifact hashes, board compatibility, and rollback behavior before release.
