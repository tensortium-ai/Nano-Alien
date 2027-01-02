# Nano Alien — Public Universe Portal

The public-facing gateway is implemented in the existing Vite + TypeScript web app.

- Cinematic responsive portal with an Atlas navigation system.
- OVERLORD / DRONE / ASCENSION architecture map.
- Hardware realm and direct technical documentation links.
- Existing Web Serial flasher remains available at /flasher.html.
- Nano Alien representative avatar, conversational interface, on-screen captions and browser speech output.

## Agent integration boundary
The portal attempts POST /v1/agent/turn with { message, channel: "public_portal" }. If unavailable, it falls back to a local project guide based on repository architecture. Browser speech synthesis provides audible output where supported. This is not a claim that a production LLM, persistent autonomous agent process, multi-agent runtime or server-side speech service is deployed. Connect a secured LLM-backed service before describing the representative as fully autonomous.

## Hardware lab
Web Serial requires a supported Chromium desktop browser on HTTPS or localhost. Unsigned development HEX loading is localhost-only. Production flashing requires a published signed release and matching hardware profile.

## Development
Run npm install and npm run dev in this directory. Build with npm run build.

## Android / PWA
The portal includes a web app manifest, installable SVG identity icon, and a scoped service worker for offline access to the public portal shell. The hardware flasher still needs a live API connection and a supported desktop Chromium browser; offline caching does not make USB flashing available offline.
