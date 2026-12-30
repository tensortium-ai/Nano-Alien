# Nano Alien Web Console

Initial responsive web shell and USB serial firmware flasher.

## Development

```sh
cd apps/web
npm install
npm run dev
```

Set `VITE_OVERLORD_API_URL` to the Overlord API origin when it is not served from the same origin. The flasher requires a secure context (HTTPS or localhost), Web Serial support, and a browser that supports WebCrypto Ed25519 verification.

## Firmware release contract

The flasher reads:

- `GET /v1/hardware/boards`
- `GET /v1/firmware/manifest/{board_profile_id}`
- `GET /v1/firmware/keys`

It verifies the Ed25519 signature over canonical JSON, downloads the HTTPS artifact, checks its declared size and SHA-256, and only then enables flashing. The artifact must be a merged ESP-IDF image suitable for writing at offset `0x0`; publishing an app-only `.bin` is not compatible.

The current generic ESP32-family profiles identify silicon only. They do not certify carrier-board flash layout, security provisioning, or peripheral wiring. A matching chip is necessary but not sufficient. Firmware release publication remains a separately gated operator action.

## Browser support

Web Serial is generally available in Chromium-based desktop browsers on secure origins. It is not available in every browser and is not a dependable Android web capability. Provide an alternative desktop workflow for unsupported environments; do not imply mobile support merely because the page is responsive.

## Safety boundary

The first implementation writes a single merged image at flash offset zero. It does not provision eFuses, configure Secure Boot/flash encryption, or erase all flash. Never use it to burn production security eFuses. Production board profiles and image compatibility must be qualified before release.
