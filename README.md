# Dolby IMS3000 for Home Assistant

[![Hassfest](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/hassfest.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/hassfest.yml)
[![HACS Validation](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/hacs.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/hacs.yml)
[![Ruff](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/ruff.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/ruff.yml)
[![Tests](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/tests.yml)
[![CodeQL](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/codeql.yml)
[![Local only](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/local-only.yml/badge.svg?branch=main)](https://github.com/Videobarista/dolby-ims3000-ha/actions/workflows/local-only.yml)
[![IoT class](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FVideobarista%2Fdolby-ims3000-ha%2Fmain%2Fcustom_components%2Fdolby_ims3000%2Fmanifest.json&query=%24.iot_class&label=IoT%20class&color=41BDF5)](#local-only)
[![Quality scale: Bronze aligned](https://img.shields.io/badge/quality%20scale-bronze%20aligned-cd7f32.svg)](#quality-scale)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![GitHub release](https://img.shields.io/github/v/release/Videobarista/dolby-ims3000-ha)](https://github.com/Videobarista/dolby-ims3000-ha/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Videobarista&repository=dolby-ims3000-ha&category=integration)

Home Assistant integration for Dolby (formerly Doremi) digital cinema servers, speaking the
native KLV control protocol on TCP **11730**.

Verified in day-to-day use against the **IMS3000** and the **DCP-2000**. It should also work
on the IMS2000, IMS1000, ShowVault and DCP-2K4, which share the same intra-theatre message
set — if you run one of those, an issue with your results is welcome.

---

## Entities

| Entity | Type | What it does |
|---|---|---|
| Media player | `media_player` | Playback state, current title, position/duration of that title, play, pause, show selection |
| Scheduler | `switch` | Enables or disables the server's automatic show scheduler |
| Delete current composition | `button` | Deletes the composition loaded in the show. Off unless *Allow deleting content* is on |
| Armed show | `select` | Picks which show playlist play actions will target |
| Playback state | `sensor` | Stopped / playing / paused |
| Current title | `sensor` | Content title of the composition on screen |
| Title timecode | `sensor` | Position in the current title, e.g. `01:25:24 / 01:25:38`, with remaining time and the playlist timecode as attributes |
| Title position, duration, time remaining | `sensor` | Progress through the composition on screen, in seconds |
| Playlist position, duration, time remaining | `sensor` | Progress through the whole show playlist, which can span many films, in seconds |
| Show playlists, compositions, keys | `sensor` | Library counts, with IDs and titles as attributes |
| Next scheduled show | `sensor` | Upcoming schedule entry and its annotation |
| Response time, last seen | `sensor` | Round-trip time of the last poll, and when the server was last reachable |
| Serial number, software version, API version, time zone | `sensor` | Diagnostic, disabled by default |
| Online | `binary_sensor` | Connectivity, stays available when the server is not |
| Show running, show loaded | `binary_sensor` | Quick automation triggers |
| Content encrypted | `binary_sensor` | Whether the running composition is AES-encrypted |

## Services

| Service | Purpose | Needs control |
|---|---|---|
| `dolby_ims3000.play_spl` | Schedules a show playlist to start after a short delay | yes |
| `dolby_ims3000.ingest_job` | Submits an ingest job | yes |
| `dolby_ims3000.validate_cpl` | Asks whether a composition is playable now, including key status | no |
| `dolby_ims3000.raw_command` | Sends a read-only protocol command and returns the decoded reply | no |

`raw_command` exists so you can look at your own hardware from Developer Tools without editing
Python. It only accepts commands that read state; anything that changes the server has its own
entity or action. Outside Home Assistant, `tools/probe.py` does the same from a terminal, with
no dependencies beyond Python 3. Start with `python3 tools/probe.py <host> --list-commands`.

Input is checked before anything is sent: playlist and composition ids must be UUIDs, the
annotation is one line of at most 127 bytes, and an ingest job description is at most 64 KiB.

### Deleting a composition

The *Delete current composition* button removes the composition that is loaded in the show,
for example a film that turns out to be faulty during a check. A deleted composition cannot be
brought back, so the button is guarded:

- It does nothing until you enable **Allow deleting content** in the integration options. That
  option is separate from playback control and off by default.
- It refuses while the show is playing. Pause or stop first.
- It reads which composition is loaded from the server at the moment you press it, so a show
  that has moved on to the next film never takes the wrong one with it.
- If the server refuses, for instance because the composition is still part of the loaded
  show, you see its answer as an error.
- Every deletion is written to the Home Assistant log at warning level, with title and UUID.

The button is a configuration entity, so it never appears on an automatically generated
dashboard. To put it on your own dashboard, add a confirmation dialog so a stray tap cannot
delete anything:

```yaml
type: button
entity: button.dolby_ims3000_delete_current_composition
name: Delete current film
icon: mdi:delete-forever
tap_action:
  action: perform-action
  perform_action: button.press
  target:
    entity_id: button.dolby_ims3000_delete_current_composition
  confirmation:
    text: Delete the film that is loaded in the show from the server? This cannot be undone.
```

The entity id above is the one you get with the default server name; check yours under
*Settings → Devices & services*. The button also carries the title and UUID of the loaded
composition as attributes (`title`, `cpl_id`), so a template or Mushroom card can show which
film it will delete.

---

## Power-down handling

Cinema servers are switched off outside show hours, including while Home Assistant itself is
restarting — so an unreachable server is treated as a normal state, not a failure, from the
very first poll onward. The media player reports `off`, the connectivity binary sensor goes
off, and everything else that depends on the server clears rather than freezing on stale data.
Setup completes normally even if the server happens to be off at the time; there is no retry
loop and no traceback in the log, only a single INFO line when the server drops out and one
when it returns. The `Last seen` sensor stays readable throughout, so history remains useful
and you can automate on the server being off.

---

## Installation

### HACS

Click the **Open in HACS** badge at the top of this page to open the repository directly in
HACS, or add it manually:
three-dot menu → **Custom repositories** → paste this repository's URL → category
**Integration** → install → restart Home Assistant.

### Manual

Copy `custom_components/dolby_ims3000` into your Home Assistant `config/custom_components/`
directory and restart.

### Configuration

Settings → Devices & Services → **Add Integration** → *Dolby IMS3000*.

You will be asked for the host, the port (default 11730) and whether to allow playback control.
Everything else lives in the integration's **Configure** dialog afterwards.

The KLV port requires no authentication — access is controlled by network reachability. Keep
your projection network segmented.

### Removal

1. Settings → Devices & Services → *Dolby IMS3000* → three-dot menu on the server →
   **Delete**. Repeat for every server you added.
2. If you installed through HACS: HACS → *Dolby IMS3000* → three-dot menu → **Remove**.
   For a manual install, delete `config/custom_components/dolby_ims3000`.
3. Restart Home Assistant.

Removing the integration changes nothing on the server itself: schedules and show playlists
created through it stay on the IMS3000.

---

## Important limitations

These are properties of the KLV protocol, not omissions in this integration.

**The KLV protocol has no stop command.** Its message set exposes play and pause only, so the
media player advertises play and pause, and no stop.

**There is no volume control.** Audio level lives in the sound processor — a CP750, CP850 or
CP950 — which is a separate device with a separate API.

**There is no "load and play".** The server plays what is already loaded and paused. Nothing
else. When nothing is loaded, this integration falls back to queueing the armed show with the
scheduler a few seconds out, which is how the scheduler is designed to be driven. If you want
deterministic starts, let shows load via the server's own schedule and use play to release them.

**Show playlists have no names of their own.** `GetSPLList` returns bare UUIDs with no
accompanying metadata — there is no command to look one up by id either. The only place a show
name appears anywhere in the protocol is a scheduler entry's annotation text, so the show
picker learns a name for an SPL once it has been seen as the current or next scheduled show,
and falls back to the UUID's first octets (`SPL 851cc838`) until then. A show played by manually
arming and pressing play, never scheduled, keeps the UUID label. Compositions do carry titles,
so the *current title* sensor always shows something readable regardless.

**Two sets of counters.** The server reports whole seconds twice: once across the entire show
playlist, which can hold many films back to back, and once for the composition currently on
screen. The media player and the *Title* sensors use the latter, the *Playlist* sensors the
former.

**There is no seek.** The message set has no cue, skip or seek command, so the media player
cannot jump to a position and its progress bar is read-only.

---

## Quality scale

This integration is aligned with the
[Home Assistant integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/):
**Bronze**. Home Assistant only grades its own core integrations, so this is not an official
rating. The rules and their status are listed in
[`quality_scale.yaml`](custom_components/dolby_ims3000/quality_scale.yaml).

Two rules are exempt. *Test before setup* deliberately does not fail setup when the server is
unreachable, because cinema servers are routinely switched off when Home Assistant starts; the
config flow verifies the host instead. *Entity event setup* does not apply, as the entities only
read polled data.

The test suite covers the config, reconfigure and options flows, setup and unload, setup
while the server is switched off, the actions and their input validation, the safeguards of
the delete button, which addresses the integration connects to, and how the protocol layer
handles malformed, oversized, truncated and unexpected replies. It runs on Home Assistant's
own test package, `pytest-homeassistant`. Run it with `pip install -r requirements_test.txt`
followed by `pytest`.

---

## Security

The KLV protocol has no authentication and no encryption: anyone who can reach TCP 11730 on
the server can control it. That cannot be fixed in an integration, only on the network.

What the integration does on its side:

- **Control is off by default** for a newly added server, and one option switches every
  write path: play, pause, the scheduler switch, `play_spl` and `ingest_job`.
- **Deleting content has its own option**, also off by default, and only the *Delete current
  composition* button uses it. Commands that store content are not in the code at all, and
  `raw_command` is limited to commands that read.
- **Replies are treated as untrusted**: frames are size-limited, every read has a timeout, a
  malformed frame drops the connection, and a reply of the wrong type is refused.
- **Nothing is stored except host, port and options.** Diagnostics leave out the serial
  number, the address, film titles, show names and schedule annotations. Composition UUIDs
  stay in, so a problem can still be traced to a composition on your own server.
- **No listening ports and no outbound connections** other than to the server you configure.
  This is checked automatically, see [Local only](#local-only).

Recommended network setup:

- Put the cinema server, projector and audio processor in their own VLAN.
- Allow only Home Assistant → server on TCP 11730. Home Assistant always opens the
  connection, so nothing needs to be allowed in the other direction.
- Reach the server's web interface only from the device you manage it with.
- Block the cinema VLAN from the internet and from other VLANs, except what it really needs,
  such as NTP and the sources it ingests from.

See [SECURITY.md](SECURITY.md) for the details and how to report a vulnerability.

### Local only

The integration only talks to your cinema server, never to the internet or any other
service. Two automated checks back the **Local only** badge:

- `scripts/check_local_only.py` (the badge's workflow) reads the manifest and the code: local
  IoT class, no cloud or webhook, no extra Python packages, no listeners or webhooks,
  connections only from `api.py`, and no hard-coded addresses. Every address comes from your
  configuration.
- The tests record every TCP connection during setup, polling and the config flow, and check
  that all of them go to the address and port you entered.

The **IoT class** badge reads the class straight from the manifest: `local_polling`, so Home
Assistant asks the server for its state on a fixed interval over your own network.

---

## Safety

This talks to equipment that runs live performances.

- Control is a per-server option. Leave it off and the integration is monitoring only: play,
  pause, scheduler changes, `play_spl` and `ingest_job` are refused with a clear error.
- Deleting content is a second, separate option. Leave it off and the delete button refuses
  every press.
- Polling is deliberately split: playback state is read often, the content catalogue rarely.
  Raise *Catalogue refresh* to keep traffic off the projection network.
- One TCP connection is held open and every command is serialised behind a lock, because the
  protocol has no way to correlate overlapping requests.

Do not point this at a production screen during a show until you have verified it on a spare unit.

---

## Protocol notes

The wire format is a SMPTE fixed-length KLV pack:

```
+----------------+---------+---------+---------------+-------------+
| 13-byte header | 3b key  | BER len | 4b request id | payload ... |
+----------------+---------+---------+---------------+-------------+
                           \______ BER covers id + payload ________/
```

The header `060E2B340205010A0E10010101` identifies a Doremi Labs DCP-2000 intra-theatre message
pack. Response keys are the request key with the middle byte incremented. Most responses end in
a single-byte return code, zero meaning success.

Protocol knowledge is derived from [`ronhanson/python-dcitools`](https://github.com/ronhanson/python-dcitools)
(MIT). Three defects in that reference are corrected here and marked `FIXED:` in `klv.py`:

1. Fixed-width text fields were padded on the **left** with NUL bytes rather than the right.
2. `AddSchedule2` and `GetScheduleInfo2` passed a `size=` argument to integer encoders that only
   accept `bit=`, so those commands could never have executed as written.
3. `GetScheduleInfo2` wired its response fields to *encoder* functions, which cannot decode.

Device information is also available over SOAP on port 80 at `/dc/dcp/ws/v1/`, with WSDL files
downloadable from the server's own web interface. That path is not used here yet.

---

## Branding

The icon and logo are a generic cinema-server mark drawn for this project — a server chassis
with a film strip and a play button. No manufacturer artwork ships here: the Dolby and Doremi
marks are trademarks of their owners and this project is not affiliated with them.

Home Assistant loads the copies in `custom_components/dolby_ims3000/brand/`. The same files sit
in `Brand/` with their sizes documented, so you can swap in your own artwork, or official logos
if you hold the rights to use them.

---

## Credits

The KLV command and response tables this implementation is built on come from
[`ronhanson/python-dcitools`](https://github.com/ronhanson/python-dcitools), MIT licensed.

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 VideoBarista.

---

This integration is an independent, community-built project. It is **not affiliated with,
endorsed by, or supported by Dolby Laboratories, Inc. or Doremi Labs** in any way. "Dolby",
"Doremi", "IMS3000" and related names are trademarks of their respective owners and are used
here only to describe the hardware this software communicates with. Use it at your own risk:
the authors accept no responsibility for disrupted screenings, damaged equipment, or any other
loss arising from its use.
