# Security

## Reporting

Use GitHub's private vulnerability reporting for this repository: **Security → Advisories → Report a vulnerability**.

If private reporting is unavailable, open a minimal public issue asking for a private contact. Do not include vulnerability details.

Do not open a public issue for:

- cartridge save corruption
- arbitrary code execution
- supply-chain or checksum bypass
- credential or secret exposure
- path traversal or unsafe file handling

Report privately to the maintainer. Include version, commit, distro, reader, and a minimal reproduction. Do not attach real saves or ROMs.

## Threat model

- Untrusted cartridge data: ROM header, save contents, save fingerprints.
- Local privilege boundaries: serial device permissions and udev rules.
- Subprocess boundaries: FlashGBX and pokebot-gen3.
- Host files: cartridge saves, bot profiles, backups, logs.
- Paths and filenames derived from cartridge metadata.

v1 performs no downloads, no update checks, and no webhook delivery. It drives the user's existing installs. Those programs may perform their own update checks; pin or disable them outside this project.

## Policy

- Never interpolate untrusted values into a shell. Use argument vectors.
- Parse cartridge data defensively with size limits; never execute data from a save or ROM.
- Do not run `sudo` automatically. Print exact commands for the user.
- Refuse cartridge writes without a verified pre-write backup and readback.
- Write only the 128 KiB save core during sync; do not write the RTC trailer implicitly.
- Keep backups after a failure and report recovery paths.
- Do not log save contents or personal paths.

## Supported versions

Only the latest release is supported. Security fixes are released as a new version.

## Telemetry

None. v1 makes no network requests. The user's browser, FlashGBX, and pokebot are separate programs.
