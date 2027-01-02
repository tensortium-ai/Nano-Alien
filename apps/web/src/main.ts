import { ESPLoader, Transport, parseIntelHex } from "@espressif/esptool-js";
import "./style.css";

type BoardProfile = {
  profile_id: string;
  display_name: string;
  chip_target: string;
  abi: string;
  board_security_profile_validated: boolean;
};

type FirmwareManifest = {
  manifest: {
    schema_version: number;
    board_profile_id: string;
    chip_target: string;
    firmware_version: string;
    artifact_url: string;
    artifact_sha256: string;
    artifact_size_bytes: number;
    partition_layout_id: string;
    abi: string;
    published_at: string;
  };
  signature: string;
  signing_key_id: string;
};

const API = (import.meta.env.VITE_OVERLORD_API_URL || window.location.origin).replace(/\/$/, "");
const app = document.querySelector<HTMLDivElement>("#app")!;
let port: any = null;
let transport: Transport | null = null;
let loader: ESPLoader | null = null;
let detectedChip = "";
let profiles: BoardProfile[] = [];
let busy = false;

app.innerHTML = `
  <header class="topbar"><a class="brand" href="/">NANO<span>ALIEN</span></a><span class="status-dot">DEVICE CONSOLE</span></header>
  <main>
    <section class="hero"><p class="eyebrow">OVERLORD / HARDWARE</p><h1>Bring your device<br><em>online.</em></h1><p class="intro">Connect an ESP32 over USB, identify its silicon, and flash a verified Nano Alien firmware image.</p></section>
    <section class="panel">
      <div class="panel-head"><div><p class="eyebrow">01 / CONNECTION</p><h2>Detect hardware</h2></div><span id="connection-state" class="pill">NOT CONNECTED</span></div>
      <p class="muted">Use a data-capable USB cable. Serial access requires a supported desktop browser and a secure context (HTTPS or localhost).</p>
      <button id="connect" class="primary">Connect USB device <span>↗</span></button>
      <div class="device-grid"><div><small>DETECTED CHIP</small><strong id="chip">—</strong></div><div><small>USB SERIAL</small><strong id="serial">Not selected</strong></div></div>
    </section>
    <section class="panel">
      <div class="panel-head"><div><p class="eyebrow">02 / FIRMWARE</p><h2>Choose compatible build</h2></div><span class="pill">SIGNED RELEASE</span></div>
      <label for="profile">Hardware profile</label><select id="profile" disabled><option>Connect a device first</option></select>
      <p id="profile-note" class="muted">The flasher will only offer a manifest matching the detected chip family. Generic profiles do not certify a carrier board's pinout, flash geometry, or security configuration.</p>
      <div id="release" class="release"><span class="muted">No firmware selected.</span></div>
      <button id="load" class="secondary" disabled>Check for firmware release</button>
    </section>
    <section class="panel">
      <div class="panel-head"><div><p class="eyebrow">03 / DEVELOPMENT</p><h2>Local test image</h2></div><span class="pill">LOCALHOST ONLY</span></div>
      <p class="muted">For hardware testing only. On localhost, load a development .hex artifact downloaded from a Nano Alien GitHub Actions run. This path is unsigned and is intentionally unavailable on hosted sites.</p>
      <label for="dev-hex">Development Intel HEX file</label><input id="dev-hex" type="file" accept=".hex,text/plain" disabled />
      <p id="dev-status" class="muted">Local development loader unavailable on this host.</p>
    </section>
    <section class="panel">
      <div class="panel-head"><div><p class="eyebrow">04 / INSTALL</p><h2>Flash device</h2></div><span class="pill">USB / SERIAL</span></div>
      <div class="warning"><strong>Hardware warning</strong><p>Flashing replaces firmware on the connected device. Use only a board/profile you have confirmed. Do not disconnect USB or remove power during writing. This flasher writes only the sparse Intel HEX regions from the signed release. Do not use padded merged binaries: they can erase data in gaps.</p></div>
      <div class="progress-wrap"><div class="progress-meta"><span id="progress-label">Waiting for firmware</span><span id="progress-value">0%</span></div><progress id="progress" max="100" value="0"></progress></div>
      <button id="flash" class="primary" disabled>Flash verified firmware</button>
      <pre id="log" aria-live="polite">Ready. Connect a board to begin.</pre>
    </section>
    <footer><span>NANO ALIEN / DEVELOPMENT TOOLING</span><span>Web Serial is not supported on all browsers or Android devices.</span></footer>
  </main>`;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const log = (message: string) => { const el = $("log"); el.textContent += `\n${message}`; el.scrollTop = el.scrollHeight; };
const setBusy = (value: boolean) => {
  busy = value;
  $("connect").toggleAttribute("disabled", value);
  $("load").toggleAttribute("disabled", value || !detectedChip);
  $("flash").toggleAttribute("disabled", value || !(currentManifest || currentDevHex) || !loader);
};
let currentManifest: FirmwareManifest | null = null;
let currentBytes: Uint8Array | null = null;
let currentHexSegments: ReturnType<typeof parseIntelHex> | null = null;
let currentDevHex = false;

function profileForChip(chip: string): BoardProfile | undefined {
  const normalized = chip.toLowerCase().replace(/[^a-z0-9]/g, "");
  return profiles.find(p => p.chip_target.toLowerCase().replace(/[^a-z0-9]/g, "") === normalized);
}

async function loadProfiles() {
  const response = await fetch(`${API}/v1/hardware/boards`);
  if (!response.ok) throw new Error(`Board profile API returned HTTP ${response.status}`);
  const data = await response.json() as { profiles: BoardProfile[] };
  profiles = data.profiles;
}

async function connectDevice() {
  if (!("serial" in navigator)) throw new Error("Web Serial is unavailable. Use Chrome or Edge on desktop over HTTPS or localhost.");
  if (port) {
    await transport?.disconnect();
    port = null; transport = null; loader = null; detectedChip = ""; currentManifest = null; currentBytes = null; currentHexSegments = null; currentDevHex = false;
    $("connection-state").textContent = "NOT CONNECTED";
    $("chip").textContent = "—"; $("serial").textContent = "Not selected";
    $("profile").setAttribute("disabled", "true");
    $("profile").innerHTML = "<option>Connect a device first</option>";
    $("release").textContent = "No firmware selected.";
    setBusy(false); return;
  }
  port = await (navigator as Navigator & { serial: { requestPort(): Promise<any> } }).serial.requestPort();
  transport = new Transport(port, false);
  loader = new ESPLoader({ transport, baudrate: 460800, romBaudrate: 115200, terminal: { clean() {}, writeLine: log, write: (data: string) => log(data) } });
  const chip = await loader.main();
  detectedChip = String(chip);
  await loadProfiles();
  const profile = profileForChip(detectedChip);
  $("connection-state").textContent = "CONNECTED";
  $("chip").textContent = detectedChip;
  $("serial").textContent = "USB serial connected";
  if (!profile) throw new Error(`No Nano Alien profile matches detected chip ${detectedChip}. No firmware will be flashed.`);
  const select = $<HTMLSelectElement>("profile");
  select.innerHTML = "";
  profiles.filter(p => p.chip_target === profile.chip_target).forEach(p => {
    const option = document.createElement("option"); option.value = p.profile_id; option.textContent = p.display_name; select.append(option);
  });
  select.value = profile.profile_id;
  select.removeAttribute("disabled");
  $("profile-note").textContent = "Detected silicon family only. Generic profile does not validate the carrier board, flash size, partition layout, or security settings.";
  log(`Detected ${detectedChip}; compatible family profile: ${profile.profile_id}`);
  $("load").removeAttribute("disabled");
  $("flash").toggleAttribute("disabled", !(currentManifest || currentDevHex));
}

function canonicalJson(value: unknown): string {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  return `{${Object.keys(value as object).sort().map(k => `${JSON.stringify(k)}:${canonicalJson((value as Record<string, unknown>)[k])}`).join(",")}}`;
}

async function verifyManifest(release: FirmwareManifest): Promise<void> {
  const keyResponse = await fetch(`${API}/v1/firmware/keys`);
  if (!keyResponse.ok) throw new Error("Could not retrieve firmware verification key.");
  const key = await keyResponse.json() as { signing_key_id: string; algorithm: string; public_key_b64: string };
  if (key.signing_key_id !== release.signing_key_id || key.algorithm !== "Ed25519") throw new Error("Firmware signing key identity mismatch.");
  const decode = (value: string) => Uint8Array.from(atob(value), c => c.charCodeAt(0));
  const publicKey = await crypto.subtle.importKey("raw", decode(key.public_key_b64), { name: "Ed25519" }, false, ["verify"]);
  const valid = await crypto.subtle.verify({ name: "Ed25519" }, publicKey, decode(release.signature), new TextEncoder().encode(canonicalJson(release.manifest)));
  if (!valid) throw new Error("Firmware manifest signature is invalid. Flashing blocked.");
}

async function fetchFirmware() {
  const profileId = $<HTMLSelectElement>("profile").value;
  if (!profileId) throw new Error("Select a hardware profile.");
  const response = await fetch(`${API}/v1/firmware/manifest/${encodeURIComponent(profileId)}`);
  if (!response.ok) throw new Error(response.status === 404 ? "No published firmware release exists for this profile yet." : `Manifest request failed: HTTP ${response.status}`);
  const release = await response.json() as FirmwareManifest;
  await verifyManifest(release);
  const m = release.manifest;
  const profile = profiles.find(p => p.profile_id === profileId);
  if (m.schema_version !== 1 || m.board_profile_id !== profileId || m.chip_target !== profile?.chip_target || m.abi !== profile?.abi) throw new Error("Manifest target/ABI does not match detected hardware profile.");
  const url = new URL(m.artifact_url);
  if (url.protocol !== "https:") throw new Error("Firmware artifact URL must use HTTPS.");
  const binaryResponse = await fetch(url);
  if (!binaryResponse.ok) throw new Error(`Firmware download failed: HTTP ${binaryResponse.status}`);
  const bytes = new Uint8Array(await binaryResponse.arrayBuffer());
  if (bytes.byteLength !== m.artifact_size_bytes) throw new Error("Firmware artifact size mismatch.");
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const hash = Array.from(digest, b => b.toString(16).padStart(2, "0")).join("");
  if (hash !== m.artifact_sha256) throw new Error("Firmware SHA-256 mismatch. Flashing blocked.");
  currentManifest = release; currentBytes = bytes; currentHexSegments = parseIntelHex(new TextDecoder().decode(bytes)); currentDevHex = false;
  $("release").innerHTML = `<strong>${m.firmware_version}</strong><span>${m.chip_target} · ${(bytes.byteLength / 1024).toFixed(0)} KiB</span><small>SHA-256 verified · Ed25519 manifest verified</small>`;
  $("flash").removeAttribute("disabled");
  log(`Verified signed release ${m.firmware_version}; ${bytes.byteLength} bytes.`);
}

async function flashDevice() {
  if (!loader || !currentBytes || (!currentManifest && !currentDevHex) || !currentHexSegments) throw new Error("Connect a device and load a verified release or localhost development HEX file first.");
  const m = currentManifest?.manifest;
  const versionLabel = m?.firmware_version ?? "UNSIGNED LOCAL DEVELOPMENT IMAGE";
  const warning = currentDevHex ? "This image is NOT signature-verified and is for local hardware testing only." : "The signed manifest and artifact digest were verified.";
  if (!confirm(`Flash ${versionLabel} to detected ${detectedChip}? ${warning} Only sparse HEX regions will be written.`)) return;
  setBusy(true);
  try {
    $<HTMLProgressElement>("progress").value = 0; $("progress-value").textContent = "0%"; $("progress-label").textContent = "Writing firmware";
    await loader.writeFlash({
      fileArray: currentHexSegments,
      flashMode: "dio",
      flashFreq: "40m",
      flashSize: "keep",
      eraseAll: false,
      compress: true,
      reportProgress: (_fileIndex: number, written: number, total: number) => {
        const percent = total > 0 ? Math.min(100, Math.round(written / total * 100)) : 0;
        $<HTMLProgressElement>("progress").value = percent; $("progress-value").textContent = `${percent}%`;
      }
    });
    $("progress-label").textContent = "Flash complete";
    log("Firmware write completed. Rebooting device.");
    await loader.after("hard_reset");
    log("Device reset requested. Confirm boot logs and enrollment separately.");
  } finally { setBusy(false); }
}

const localHost = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);
const devInput = $("dev-hex") as HTMLInputElement;
if (localHost) {
  devInput.disabled = false;
  $("dev-status").textContent = "Local-only unsigned development flashing is enabled. Confirm the target board and artifact before writing.";
  devInput.addEventListener("change", async () => {
    try {
      const file = devInput.files?.[0];
      if (!file) return;
      if (!file.name.toLowerCase().endsWith(".hex")) throw new Error("Select a sparse Intel HEX (.hex) development artifact.");
      const bytes = new Uint8Array(await file.arrayBuffer());
      const segments = parseIntelHex(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
      if (!segments.length) throw new Error("HEX file contains no flash segments.");
      currentManifest = null; currentBytes = bytes; currentHexSegments = segments; currentDevHex = true;
      $("release").textContent = "UNSIGNED LOCAL DEVELOPMENT IMAGE — signature not checked";
      $("dev-status").textContent = `${file.name} · ${(bytes.byteLength / 1024).toFixed(0)} KiB · HEX parsed`;
      $("flash").toggleAttribute("disabled", !loader);
      log(`Loaded unsigned local development HEX: ${file.name}. Review target compatibility before flashing.`);
    } catch (e) { currentDevHex = false; currentHexSegments = null; $("flash").setAttribute("disabled", "true"); log(`ERROR: ${String(e)}`); }
  });
} else {
  devInput.hidden = true;
  devInput.parentElement?.setAttribute("hidden", "true");
}

$("connect").addEventListener("click", () => connectDevice().catch(e => log(`ERROR: ${String(e)}`)));
$("load").addEventListener("click", () => fetchFirmware().catch(e => log(`ERROR: ${String(e)}`)));
$("flash").addEventListener("click", () => flashDevice().catch(e => log(`ERROR: ${String(e)}`)));
