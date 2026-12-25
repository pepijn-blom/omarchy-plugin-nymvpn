<div align="center">

# Omarchy NymVPN Plugin

<p align="center">
  <strong>Native bar widget and control panel for <a href="https://nym.com/pricing?ref=NYM-PEPIJN">NymVPN</a> on <a href="https://omarchy.org/">Omarchy Linux</a></strong>
</p>

<p align="center">
  <a href="https://github.com/pepijn-blom/omarchy-plugin-nymvpn/blob/master/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="License: MIT"></a>
  <a href="https://omarchy.org/"><img src="https://img.shields.io/badge/Platform-Omarchy%20Linux-00c2cb.svg?style=flat-square" alt="Platform: Omarchy Linux"></a>
  <a href="https://nym.com/pricing?ref=NYM-PEPIJN"><img src="https://img.shields.io/badge/NymVPN-2026.17%2B%20(tested%202026.18.0)-00ebaa.svg?style=flat-square" alt="NymVPN: 2026.17+ (tested 2026.18.0)"></a>
  <a href="https://quickshell.outfoxxed.me/"><img src="https://img.shields.io/badge/UI-Quickshell%20%2F%20QML-ff4081.svg?style=flat-square" alt="Quickshell / QML"></a>
  <a href="tests/"><img src="https://img.shields.io/badge/Tests-119%20Python%20%2B%20Model.js-34d399.svg?style=flat-square" alt="Tests: 119 Python + Model.js"></a>
</p>

<p align="center">
  Toggle tunnels, switch routing modes, pick entry/exit gateways, monitor fair-use quotas in real time,<br>
  and manage process-level split tunneling directly from your Omarchy status bar.
</p>

---

### Overview Video

<a href="docs/omarchy-nymvpn-promo.mp4">
  <img src="docs/promo-thumbnail.png" width="760" alt="Omarchy NymVPN Overview Video (0:56)" />
</a>
<br>
<sub><i><a href="docs/omarchy-nymvpn-promo.mp4">Watch the 56-second overview video</a> (MP4 · 1080p) — 2-hop vs. 5-hop mixnet, Auto-exclusions, Split tunneling, Mixnet tuning, and local SOCKS5 proxy.</i></sub>

---

### Interface Overview

| Home Control Panel | Split Tunneling |
| :---: | :---: |
| <img src="docs/screenshots/panel-home.png" width="375" alt="NymVPN Home Control Panel" /> | <img src="docs/screenshots/split-tunneling.png" width="375" alt="NymVPN Split Tunneling" /> |
| <sub><i>Profile & inline Fast/Mixnet mode switcher, Auto/Random entry & exit dropdowns, allowance meter, and slide-over menu.</i></sub> | <sub><i>Master toggle, desktop app catalog with icons, Direct vs. Via NymVPN segmented controls, and wrapper/PID tracking.</i></sub> |

| Mixnet Tuning | Settings — General |
| :---: | :---: |
| <img src="docs/screenshots/mixnet-tuning.png" width="375" alt="NymVPN Mixnet Tuning" /> | <img src="docs/screenshots/settings.png" width="375" alt="NymVPN Settings General Tab" /> |
| <sub><i>Live expected packet rate & RTT latency preview, continuous traffic rate, cover traffic multiplier, and mixing delay.</i></sub> | <sub><i>Tabbed Settings hub (General, Network, Proxy, Telemetry) with privacy/tunnel toggles and Your account access.</i></sub> |

| Settings — Network | Settings — Proxy |
| :---: | :---: |
| <img src="docs/screenshots/settings-network.png" width="375" alt="NymVPN Settings Network Tab" /> | <img src="docs/screenshots/proxy.png" width="375" alt="NymVPN Settings Proxy Tab" /> |
| <sub><i>Anti-censorship (bridges, transport pin, domain fronting), DNS customization, and destination Geo-exclusion.</i></sub> | <sub><i>Built-in 5-hop mixnet SOCKS5 app proxy (usable alongside 2-hop Fast mode) and HTTP RPC wallet proxy.</i></sub> |

</div>

<br>

> [!NOTE]
> This is an unofficial third-party Quickshell plugin (`pepijn-blom.nymvpn`). It communicates with the `nym-vpnc` command-line client, which interfaces via Polkit-secured RPC to the local `nym-vpnd` system daemon. It does not install NymVPN itself and is not officially affiliated with Nym.

---

## ✨ Features

- 🟢 **Live Bar Indicator**: Crisp Nym **N** glyph with animated traffic tracers, stateful color pulsing, and warning badges.
- ⚡ **Profiles & Inline Routing Mode**: Pick `Fastest`, `Safest`, `Private`, or `Random` — or switch **Fast** (2-hop WireGuard) / **Mixnet** (5-hop Sphinx) inline and automatically mark divergent configs as **Custom**.
- 📱 **Multi-Screen Slide-Over Interface**: Clean Home overview with non-clipping Route & Allowance summary, sliding horizontally into dedicated full-height views:
  - **Split Tunneling**: Dedicated subscreen with master toggle, installed desktop app catalog with icons, `[ Direct | Via NymVPN ]` segmented pills, `Apps | Direct | Running` filter tabs, custom executable/process quick-add, and exact `/usr/bin` wrapper-script path resolution (e.g., `/usr/bin/brave-origin` → `/opt/brave-origin-bin/brave`, never shared runtimes or bare basenames).
  - **Mixnet Tuning**: Live expected **Packet rate** & **RTT latency** preview, continuous traffic sending rate (`2 Mbps` / `1 Mbps` / `0.7 Mbps`), background cover traffic multiplier (`Low` / `5x` / `10x` / `20x`), packet mixing delay (`0–200 ms`), and Save / Restore defaults.
  - **Tabbed Settings Hub (`General | Network | Proxy | Telemetry`)**:
    - **General**: Privacy & Tunnel toggles (including daemon `auto-connect`) and **Your account** (allowance bar, subscription expiry, on-demand copyable Account/Device IDs, and 2-step Log out).
    - **Network**: **Anti-censorship** (dVPN bridge mode `Off | Auto | On`, transport pin `Default | QUIC | TLS | SSH`, and domain fronting), **DNS customization** (default resolvers + Quad9 toggle and custom IPv4/IPv6/DoT/DoH/DoQ/DoH3 servers), and **Geo-exclusion**.
    - **Proxy**: Built-in SOCKS5 (5-hop mixnet app proxy, usable alongside 2-hop Fast mode) and HTTP RPC (wallet) proxy controls with one-click copy.
    - **Telemetry**: Crash reporting, anonymous metrics, and one-click daemon diagnostics.
- 🌍 **Searchable Gateway Pickers**: Dynamic entry and exit country selection with local caching.
- 🔒 **Privacy-First Sign-in & Queries**: Recovery phrase is read on stdin in `login.py` and forwarded over the Unix socket; `status.py` never emits `accountIdentity` (Account & Device IDs are loaded on demand only when opening **Your account**).
- ⌨️ **Vim-Inspired Keyboard Workflow**: Navigate menus, subscreens, and Split Tunneling rows via keyboard.
- 🔌 **Omarchy IPC API**: Full automation support via `omarchy-shell` commands.

---

## 🎨 Bar Icon States

The bar widget uses the official NymVPN **N** mark drawn as crisp geometric glyphs that remain razor-sharp at high-DPI bar scales.

| State | Visual Indicator | Meaning |
| :--- | :--- | :--- |
| **Connected (Fast)** | Solid cyan **N** with diagonal packet dot | WireGuard 2-hop tunnel established and active |
| **Connected (Mixnet)** | Solid cyan **N** with bi-directional dots | 5-hop Mixnet tunnel active with cover traffic tracer |
| **Connecting** | Rhythmic pulse animation | Daemon establishing handshake and routing paths |
| **Disconnected** | Dimmed monochrome glyph | Tunnel inactive; traffic bypasses VPN |
| **Warning / Action Needed** | Amber badge indicator | Daemon unreachable or no account credentials stored |

---

## ⌨️ Controls & Shortcuts

### Mouse Gestures

| Action | Result |
| :--- | :--- |
| **Left Click** | Open / close the interactive control panel |
| **Right Click** | Instantly toggle tunnel connection (or focus sign-in if unauthenticated) |
| **Middle Click** | Refresh daemon state, gateway caches, and bandwidth quotas |

### Panel Keyboard Shortcuts

| Keybinding | Action |
| :--- | :--- |
| <kbd>j</kbd> / <kbd>k</kbd> or <kbd>↓</kbd> / <kbd>↑</kbd> | Move navigation focus up and down (Home & Split Tunneling) |
| <kbd>h</kbd> / <kbd>l</kbd> or <kbd>←</kbd> / <kbd>→</kbd> | Cycle Profile/Mode on Home, or toggle Direct/Via NymVPN in Split Tunneling |
| <kbd>Enter</kbd> / <kbd>Space</kbd> | Toggle focused setting, activate control, or open subscreen |
| <kbd>/</kbd> | Focus search / custom rule input inside Split Tunneling |
| <kbd>Backspace</kbd> | Navigate back one screen when on a subscreen |
| <kbd>t</kbd> | Toggle VPN connection state |
| <kbd>r</kbd> | Refresh daemon status and gateway catalog |
| <kbd>x</kbd> / <kbd>d</kbd> | Force disconnect (`nym-vpnc disconnect --wait`) |
| <kbd>Esc</kbd> | Navigate back one screen (or dismiss panel from Home / clear focused field) |
| <kbd>Enter</kbd> (in Split search) | Exclude custom binary or absolute path when typed directly |

---

## 🏗️ Architecture

```mermaid
flowchart TD
    subgraph UI["Omarchy Bar & Quickshell"]
        Bar["Bar Widget<br/><code>NymVpnIcon.qml</code>"]
        Panel["Slide-Over Panel<br/><code>Panel.qml</code> · <code>*View.qml</code>"]
        Service["Service Controller<br/><code>Service.qml</code> · <code>Model.js</code>"]
        IPC["IPC Interface<br/><code>omarchy-shell summon / toggleVpn</code>"]
    end

    subgraph Helpers["Python Backend Helpers"]
        Status["<code>status.py</code><br/>State · Gateway Cache · Quotas"]
        Split["<code>split.py</code><br/>App Discovery · PID Sync · Wrappers"]
        Rpc["<code>daemon_rpc.py</code><br/>Socket gRPC · Fronting & Mixnet"]
        Login["<code>login.py</code><br/>Masked Stdin Auth"]
    end

    subgraph System["Local System Daemons"]
        CLI["<code>nym-vpnc</code><br/>NymVPN Core CLI"]
        Polkit["Polkit Policy<br/><code>50-nym-vpn.rules</code>"]
        Daemon["<code>nym-vpnd</code><br/>Systemd Service"]
    end

    subgraph Network["Nym Privacy Network"]
        WG["2-Hop WireGuard Tunnel<br/><i>Fast Mode</i>"]
        Mixnet["5-Hop Sphinx Mixnet<br/><i>Mixnet Mode</i>"]
    end

    Bar <--> Service
    Panel <--> Service
    IPC <--> Service
    Service --> Status & Split & Rpc & Login
    Status & Split --> CLI
    Status --> Rpc
    Rpc & Login -- "Direct UNIX Socket" --> Daemon
    CLI -- "UNIX Domain Socket" --> Daemon
    Polkit -. "Permits without sudo" .-> Daemon
    Daemon --> WG & Mixnet
```

---

## 📦 Requirements

- **Linux Platform**: Omarchy Linux with Quickshell plugin support.
- **`nym-vpnc` (`>= 2026.17.0`, tested with `2026.18.0`)**: CLI client from `nym-vpn-core` on system `PATH` (separate binary from `nym-vpn-app`; AUR: `nym-vpnc-bin`).
- **`nym-vpnd` (`>= 2026.17.0`, tested with `2026.18.0`)**: Running system daemon matching your `nym-vpnc` version (AUR: `nym-vpnd-bin`, typically enabled via systemd: `sudo systemctl enable --now nym-vpnd`).
  - *Version note*: `2026.17.0+` is required for full feature support (`auto-connect`, Quad9 default DNS toggle, and bridge transport pinning); `2026.18.0` aligned CLI output formatting is supported and recommended. Check your installed versions with `nym-vpnc --version` and `nym-vpnd --version`.
- **Polkit Authorization**: Rule allowing socket communication without interactive root password prompts.
- **[Nym Account](https://nym.com/pricing?ref=NYM-PEPIJN)**: Valid account on device (sign in directly from the panel using your recovery phrase).

### Polkit Configuration

`nym-vpnd` runs as `root` and guards its local Unix RPC socket with the Polkit action `com.nymvpn.vpnd.unix-access`. NymVPN's default Polkit policy requires interactive authentication (`auth_self` on active local sessions, `auth_admin` otherwise), which would otherwise pop up a password prompt on every status refresh, toggle, or gateway query.

To allow the bar widget and `nym-vpnc` to talk to `nym-vpnd` seamlessly, configure `/etc/polkit-1/rules.d/50-nym-vpn.rules`:

```javascript
polkit.addRule(function(action, subject) {
    if (action.id === "com.nymvpn.vpnd.unix-access" &&
        subject.local && subject.active &&
        (subject.isInGroup("wheel") || subject.isInGroup("nym-vpn"))) {
        return polkit.Result.YES;
    }
});
```

**What this rule actually does:**
- **`action.id === "com.nymvpn.vpnd.unix-access"`**: Scoped strictly to connecting to `nym-vpnd`'s Unix socket. It does **not** grant `sudo`, root shell access, or permissions for any other system daemon.
- **`subject.local && subject.active`**: Applies only to a user physically logged into the currently active local desktop session—remote SSH sessions, inactive/locked sessions, and other users are excluded.
- **`subject.isInGroup("wheel") || subject.isInGroup("nym-vpn")`**: Restricted to users who are either local administrators (`wheel`) or explicitly added to the `nym-vpn` group.
- **`return polkit.Result.YES`**: Skips the interactive Polkit password prompt when all three checks pass; anything else falls through to Polkit's default authentication prompt.

- **Security scope**: With this rule installed, any process running as your user inside your active local session can query NymVPN status, change tunnel settings, or connect/disconnect without a password prompt (the same trust boundary as running `nym-vpnc` passwordlessly). For tighter scoping, remove the `wheel` check and use only a dedicated `nym-vpn` group, or omit the rule to keep Polkit password prompts.

> [!TIP]
> A reference policy is included in `polkit/50-nym-vpn.rules`. You can install it automatically by running `./install --polkit` (requires sudo) or manually:
> ```bash
> sudo install -D -m 0644 polkit/50-nym-vpn.rules /etc/polkit-1/rules.d/50-nym-vpn.rules
> ```

---

## 🚀 Installation

### Option 1: Via Omarchy Plugin Manager (Recommended)

```bash
omarchy plugin add https://github.com/pepijn-blom/omarchy-plugin-nymvpn.git --enable
```

To configure the Polkit rule after plugin manager installation:
```bash
~/.config/omarchy/plugins/pepijn-blom.nymvpn/install --polkit --no-enable
```

### Option 2: From Local Repository

```bash
git clone https://github.com/pepijn-blom/omarchy-plugin-nymvpn.git
cd omarchy-plugin-nymvpn
./install
```

To install the Polkit rule simultaneously:
```bash
./install --polkit
```

> [!IMPORTANT]
> If the icon does not appear on your bar immediately following first installation, execute:
> ```bash
> omarchy restart shell
> ```
> This clears Quickshell's cached QML bytecode and loads the new widget definition.

---

## ⚙️ Split Tunneling (Bypass VPN)

Standard Linux `nym-vpnc` only supports exclusion by active PID. For ephemeral commands (such as `ssh` or `curl`) and desktop launchers that wrap binaries (such as `/usr/bin/brave-origin` → `/opt/brave-origin-bin/brave`), sockets open before background synchronization runs or execute from a resolved app binary path.

This plugin resolves both via the dedicated **Split tunneling** slide-over screen:
1. **Path-Scoped Desktop App Catalog**: Discovers installed `.desktop` applications (`split.py list-apps`), resolves symlinks and root-owned `/usr/bin` shell wrappers to canonical executable paths (skipping shared runtimes such as Electron, Python, or `env` and never matching bare basenames), and shows live bypassed PIDs alongside `[ Direct | Via NymVPN ]` segmented pills.
2. **Master Toggle**: Enable or pause all bypass rules from Screen 2 (`split.py clear` clears daemon PIDs and removes plugin-managed wrappers while preserving your saved rules).
3. **Zero-Latency Wrappers**: When you exclude a `/usr/bin` command (e.g. `ssh` or `/usr/bin/brave-origin`), the plugin generates a specialized `# omarchy-nymvpn-bypass` wrapper in `~/.local/bin` calling `/usr/bin/nym-exclude`.
4. **Explicit Executable Paths**: Search running processes in the **Running** tab (only entries with a resolved executable path can be toggled) or type any absolute executable path (`/…`) and press `Enter` to add a custom rule. Bare process names are rejected.

> [!NOTE]
> Attaching an already-running process does not retroactively migrate existing open TCP/UDP sockets. Restart the bypassed application or toggle the VPN connection after adding. Webapps launched inside your browser share the browser process.

---

## 🔒 Privacy & Security Design

- **Redacted Snapshots & On-Demand Account IDs**: `status.py` redacts account addresses (`n1...`) from polled snapshots and never persists them in plugin settings. Public Account and Device IDs are queried on demand only while the **Your account** screen is open and cleared when leaving that screen, closing the panel, or signing out.
- **Zero-Telemetry Default**: Sentry crash reporting and anonymous network statistics default to **off**. Toggling them synchronizes directly with `nym-vpnc sentry` and `nym-vpnc network-stats`.
- **Protected Recovery Phrase Ingestion**: `login.py` receives the recovery phrase on stdin and never from argv or the environment. It is written only into a `StoreAccount` request on the `nym-vpnd` unix socket. The phrase is not placed in a process argument, so it is not visible in `/proc/<pid>/cmdline`. Structured error kinds and sanitized details are returned so failures are actionable, while the recovery phrase (including any 3 consecutive words from it) and account addresses (`n1…`) are stripped from error text. Plugin settings do not store the phrase.
- **Local Persistence Boundary**: The daemon manages credentials securely in its own keystore; this plugin retains zero credentials.

---

## 💻 CLI & IPC Automation

Control the VPN widget from your terminal, custom scripts, or Hyprland keybindings via Omarchy IPC:

```bash
# Summon or dismiss the control panel
omarchy-shell shell summon pepijn-blom.nymvpn

# Toggle connection state
omarchy-shell pepijn-blom.nymvpn toggleVpn

# Query JSON status snapshot
omarchy-shell pepijn-blom.nymvpn status

# Open specific slide-over screens
omarchy-shell pepijn-blom.nymvpn openSplitTunnel
omarchy-shell pepijn-blom.nymvpn openMixnetTuning
omarchy-shell pepijn-blom.nymvpn openSettings
omarchy-shell pepijn-blom.nymvpn openProxy
omarchy-shell pepijn-blom.nymvpn openSettingsTab telemetry
omarchy-shell pepijn-blom.nymvpn openAccount

# Toggle split tunneling or anti-censorship modes
omarchy-shell pepijn-blom.nymvpn setSplitEnabled false
omarchy-shell pepijn-blom.nymvpn setBridgeMode auto
omarchy-shell pepijn-blom.nymvpn setFrontingMode always

# Force immediate tunnel teardown
nym-vpnc disconnect --wait
```

---

## 🛠️ Development & Testing

Run the test suite and validate the plugin manifest:

```bash
# Run unit tests (Python + QML Model.js)
make test

# Run tests and validate manifest against Omarchy standards
make validate
```

- `tests/test_status.py`: Covers CLI parser output fixtures, 2026.17–2026.18 tunnel/DNS/SOCKS5/auto-connect parsing, custom profile derivation, and gateway parsing.
- `tests/test_daemon_rpc.py`: Covers protobuf encoding/decoding, mixnet range checks, and Unix-socket gRPC calls for fronting mode and mixnet traffic config.
- `tests/test_login.py`: Covers credential ingestion and socket sign-in, including that the phrase is not a process argument.
- `tests/test_split.py`: Covers PID matching, desktop app discovery, wrapper-script target resolution, `clear`, and wrapper lifecycle.
- `tests/test_model.js`: Covers JavaScript state reconciliation, profile derivation, mixnet estimators, split catalog merging/filtering, and UI validators.

Gateway queries are cached under `$XDG_CACHE_HOME/omarchy-nymvpn` with a 5-minute TTL.

---

## 🗑️ Uninstallation

### Via Omarchy Plugin Manager

```bash
omarchy plugin remove pepijn-blom.nymvpn --yes
```

To clean up bypass wrappers and Polkit rules:
```bash
./uninstall --polkit
```

### From Local Repository

```bash
./uninstall
# Or to also clean up Polkit policies in /etc (requires sudo):
./uninstall --polkit
```

---

## ❤️ Support & Referral

Thinking of trying NymVPN? Scan the QR code or use the link below with referral code `NYM-PEPIJN`:

<p align="center">
  <a href="https://nym.com/pricing?ref=NYM-PEPIJN">
    <img src="docs/nym-referral-NYM-PEPIJN.png" width="180" alt="NymVPN Referral QR Code (NYM-PEPIJN)" />
  </a><br>
  <a href="https://nym.com/pricing?ref=NYM-PEPIJN"><strong>https://nym.com/pricing?ref=NYM-PEPIJN</strong></a>
</p>

---

## 📄 License

Distributed under the [MIT License](LICENSE).  
Copyright © 2026 Pepijn Blom

---

> [!NOTE]
> **Referral notice:** Links to NymVPN in this repository include my referral code (`NYM-PEPIJN`). Signing up through them helps me out to pay for my own VPN bill—thank you!
