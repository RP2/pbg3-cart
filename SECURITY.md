# Security

## Reporting

Do not open a public issue for:

- cartridge save corruption
- arbitrary code execution
- supply-chain or checksum bypass
- credential or webhook secret exposure
- path traversal or unsafe file handling

Report privately to the maintainer. Include version, commit, distro, reader, and a minimal reproduction. Do not attach real saves or ROMs.

## Threat model

- Untrusted downloads: uv, Python, pokebot, FlashGBX, libmgba.
- Untrusted cartridge data: ROM header, save contents, save fingerprints.
- Local privilege boundaries: serial device permissions, udev.
- Outbound webhook endpoints and secrets.
- Shell and process invocation.

## Policy

- Verify every downloaded artifact against a pinned SHA-256. TLS is required.
- Never interpolate untrusted values into a shell. Use argument vectors.
- Parse cartridge data defensively with size limits; never execute data from a save or ROM.
- Do not log webhook secrets. Redact URLs and tokens.
- Do not run `sudo` automatically. Print exact commands for the user.
- Refuse cartridge writes without a verified pre-write backup and readback.
- Keep the previous runtime generation for rollback.

## Supported versions

Only the latest release is supported. Security fixes are released as a new pinned manifest generation.

## Telemetry

None. Network access is limited to pinned downloads, update checks the user requests, and configured webhooks.
