<div align="center">
  <img src="Telegram/Resources/art/saga_1024.png" alt="SAGA Desktop" width="144" />

  <h1>SAGA Desktop</h1>

  <p>
    <strong>An accessibility-first, privacy-focused Telegram Desktop client for blind, low-vision, and sighted people.</strong><br />
    Screen-reader-native UI (NVDA, JAWS, Narrator), Ghost Mode with exceptions, a local anti-recall archive, Reply Later reminders, SendGuard, message filters, protected profiles, translations, and deep customization.
  </p>

  <p>
    <a href="https://github.com/BlindMaster24/SAGA/actions/workflows/build.yml"><img src="https://img.shields.io/github/actions/workflow/status/BlindMaster24/SAGA/build.yml?branch=dev&amp;style=flat-square&amp;label=build" alt="Build status" /></a>
    <a href="https://github.com/BlindMaster24/SAGA/releases"><img src="https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-181717?style=flat-square" alt="Supported platforms" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPLv3-blue?style=flat-square" alt="GPLv3 license" /></a>
  </p>

  <p>
    <a href="#downloads"><strong>Download</strong></a> &nbsp;|&nbsp;
    <a href="#features"><strong>Features</strong></a> &nbsp;|&nbsp;
    <a href="README-RU.md"><strong>Русский</strong></a> &nbsp;|&nbsp;
    <a href=".github/CONTRIBUTING.md"><strong>Contributing</strong></a>
  </p>

</div>

---

## About SAGA

**SAGA** stands for **Screen-reader Accessibility for Gram Apps**.

**SAGA is a community-built, accessibility-first Telegram Desktop client, created with and for blind and low-vision users as well as sighted people.** It is not a stripped-down "blind mode" client: it is a full desktop Telegram client where NVDA, JAWS, Windows Narrator, keyboard navigation, and everyday Telegram workflows work out of the box, while remaining comfortable and private for everyone.

**SAGA is more than an accessibility project.** Accessibility is our foundation, not the whole product. SAGA is also a privacy-, archive-, and productivity-focused Telegram Desktop fork: Ghost Mode with per-chat and folder exceptions, a local anti-recall archive with encrypted backups and account transfer, Reply Later reminders, SendGuard, regex message filters and shadow bans, notification batching, chat PIN locks, streamer mode, protected profiles with emergency rules, auto-updated community translations, message shots, and deep interface customization. All of it sits on the full Telegram Desktop client, and none of it is required to use SAGA. See the [feature tour](#features) below and the [feature guide](docs/features.md).

### More than accessibility: the other pillars

- **Privacy and Ghost Mode** - hide receipts, stories, online status, typing and upload activity; send through Schedule Messages without appearing online; and keep normal receipts only where you choose with per-chat and folder exceptions.
- **Local memory and anti-recall** - keep deleted messages and edit revisions, search the local archive, export encrypted backups, read offline history snapshots, and move settings plus archive to a new PC with Account Transfer (login credentials are never exported).
- **Everyday focus tools** - Reply Later reminders, SendGuard account labels and work-chat confirmations, notification batching, regex/shared filters, shadow bans, chat PIN locks, and Streamer Mode.
- **Account protection and portability** - optional Double Bottom protected profiles with encrypted vaults, master/set passcodes, emergency rules, and QR-based re-login plus archive import on a new computer.
- **Translations, rendering, and customization** - message translation providers, auto-updated SAGA locale packs, Message Shot, download organization by topic/type, wide message layout, fonts, menu and tray controls, reactions, and dozens of quality-of-life toggles.
- **Accessibility as the baseline** - NVDA/JAWS/Narrator semantics and keyboard navigation reach across all of these tools; they are not a separate "blind mode".

SAGA is built on [Telegram Desktop](https://github.com/telegramdesktop/tdesktop) and continues the SleepyGram/AyuGram lineage. Our goal is parity in independence: features in the official Telegram Desktop client, including the newest official-only additions, should actually work with a screen reader in SAGA too: controls, labels, states, focus movement, and actions must be operable, not merely listed in the menu. We also learn from modern clients such as [Unigram](https://github.com/UnigramDev/Unigram), while keeping Telegram Desktop as the technical foundation. SAGA is independent and unofficial and is not affiliated with Telegram or Unigram. Blind and low-vision contributors use modern AI-assisted development where it helps us audit Telegram Desktop, close accessibility gaps, write tests, and ship features faster, while people review and verify the results.

### Why SAGA is a fork, not only upstream pull requests

Official Telegram Desktop is developed by Telegram on its own roadmap and does not include SAGA's features. Ghost Mode with per-chat and folder exceptions, the local anti-recall archive with encrypted backups and account transfer, Reply Later reminders, SendGuard, regex message filters and shadow bans, protected profiles with emergency rules, auto-updated community translations, and the client accessibility Provider layer for painted lists and menus are not in the official client and are not planned to appear there. If official Telegram already provided them, this fork would make no sense. The author does not send changes upstream and does not wait for upstream review. SAGA develops, tests, and ships these optional features independently. Example: a focused accessibility fix, privacy option, or productivity tool reaches users here now instead of waiting for an upstream PR that is not part of the plan.

**Accessibility is the baseline; everything else is optional.** Extra features such as Ghost Mode, Reply Later, local history, own translations, and future AI-agent/MCP automation are opt-in or easy to ignore. No one is forced to use extra features. If you do not want an integration, leave it off: planned MCP support, if it is added, will be **disabled by default** and require explicit permission so blind users can automate routine work while staying in control.

**We are glad to receive contributions** from blind and low-vision users, sighted developers and testers, and AI-assisted contributors. If something is harder to operate with a screen reader, or works in official Telegram or another client but not here, please tell us. Accessibility must not regress just to make a visual change look nicer.

**Own identity with migrations.** SAGA has its own application identifiers and data directory, and migrates existing AyuGram and SleepyGram profiles on first launch. Legacy preference namespaces, settings transfers, and links stay compatible. See [Compatibility and migrations](#compatibility-and-migrations) below.

## Features

SAGA is a complete Telegram Desktop client, not a separate "blind mode". **Accessibility is part of the baseline** and works without tuning, while extra privacy, productivity, and customization tools are optional and mostly opt-in. Most of them live in **Settings -> SAGA Preferences** (also available as `tg://sagasettings`) under **General**, **Appearance**, **Chats**, **Ghost Mode**, **Filters**, and **Tools**, plus message/chat context menus, the tray, the main menu, and the lock screen.

### Accessibility that reaches the painted UI

- **Screen-reader semantics for custom-drawn Telegram controls** - SAGA ships a Qt accessibility Provider layer with roles, names, states (checked, selected, expanded, focused, disabled), values, selection, actions, and structure/focus change events for controls that otherwise expose only a painted rectangle. NVDA, JAWS, and Windows Narrator are the main Windows targets; keyboard navigation works everywhere.
- **Migrated surfaces include** emoji and reactions panels, reaction strips, stickers, GIFs, stories, multi-select forwarding, the forward-to picker, account/chat lists, discrete sliders, tab bars, and painted menu/action lists. See the [accessibility plan](docs/accessibility-plan.md) and [implementation notes](docs/accessibility-implementation.md).
- **Examples:** open the emoji picker, type a search query, hear how many results were found and which emoji is focused, move with arrows or Page Up/Page Down, and press Enter to insert; or open Forward, hear the destination chat list, move through recipients, and hear which options are checked before confirming.
- **No sighted penalty:** the same UI, layout, and shortcuts are used by everyone. Accessibility fixes must not remove or hide visible functionality; remaining work and per-task speech checks are tracked in the [accessibility journeys](docs/accessibility-journeys.md) and [.opencode/skills/telegram-accessibility/SKILL.md](.opencode/skills/telegram-accessibility/SKILL.md).

### Ghost Mode - private reading with deliberate exceptions

**Where:** Settings -> SAGA Preferences -> Ghost Mode, the drawer/tray Ghost Mode toggle, the Ghost Mode shortcut, and per-chat menus.

- **Hide activity:** don't read messages, don't read stories, don't send online packets, and don't send typing/upload progress. Optional **Go Offline Automatically**, **Remember Ghost Read** (keep local read markers), and **Read on Interact** (mark a chat read when you send/reply/react instead of on open).
- **Schedule Messages:** sends outgoing messages through Telegram's scheduled-message path after about 12 seconds (longer for media), so the client does not have to come online at send time. Avoid unreliable networks or time-critical messages.
- **Send Without Sound:** Never / When using Ghost Mode / Always, for quiet outgoing messages by default.
- **Story Ghost Mode Alert:** asks before opening a story whether to switch Ghost Mode on; viewing stories can be hidden without affecting messages.
- **Per-chat read receipts:** Inherit account setting / Read Locally / Send Read Receipts, plus per-chat exclusions (use default, don't read, always read, don't type, always type).
- **Ghost exceptions:** choose chats and folders where receipts and typing/upload activity are sent normally while Ghost Mode is on. Opening a folder tab to pick chats does not mark that folder read; **online status stays hidden for the whole account**, story views are unaffected by exceptions, and a per-chat read-receipt choice takes priority.
- **Global vs per-account settings:** use one Ghost configuration for all accounts or separate settings per account. Shift-click an option to keep it fixed when toggling Ghost Mode.
- **Why/examples:** read a work channel without sending blue ticks, keep normal receipts in a family chat through Ghost exceptions, or open a sensitive chat without appearing online. Ghost Mode controls what this client sends to Telegram; it does not control what other people see on their own devices or what Telegram stores server-side.

### Local archive: anti-recall, edit history, backups, and transfer

**Where:** Settings -> SAGA Preferences -> Tools -> Archive and Transfer, plus message context menus and chat menus.

- **Save Deleted Messages:** keep messages you have seen locally after they are deleted for you or everyone (per-chat choice Inherit / On / Off; optional for bot dialogs; translucent deleted markers; "Delete keep locally"; view/clear deleted messages). **Save Edits History** stores previous revisions; compare older/newer revisions from the message menu and search edited messages.
- **Local archive search:** search saved deleted and edited messages by text, date range, and type. Results remain on this device in the local encrypted archive database.
- **Encrypted archive backup:** export selected archive records to a password-protected file (password at least 8 characters) and import it later with duplicate detection. Encryption is tied to the account; a file from another account or with the wrong password is rejected cleanly.
- **Account Transfer wizard:** prepares the settings JSON and an encrypted text archive for moving your SAGA setup to another computer. It never exports login credentials or authorization data: on the destination, install SAGA, sign in again by QR code (or normal login), then import the settings and archive files from General -> Archive and Transfer.
- **Offline history:** store local snapshots of chat messages and attachment manifests so you can still open and read an archived copy when the chat is unavailable from Telegram. The UI clearly marks archived text when live history cannot be loaded.
- **Local read marks and local online markers:** keep local read timestamps and last-online hints to show when Telegram itself does not provide them.
- **Why/examples:** someone deletes a message or edits it to say something else; a channel you follow removes a post; you need your evidence, notes, or receipts on a new PC without exporting your Telegram login.

### Reply Later - reminders for individual messages

Open a message menu and choose **Reply Later**: presets are **In one hour**, **This evening**, and **Tomorrow morning**, or pick a custom date/time. The reminder is stored locally with the peer, topic, message, preview, and due time. Open **Reply Later** from the menu to see upcoming/due items, jump back to the original message, snooze, or remove it. **Example:** a client asks for a file "tomorrow morning"; set the preset and get a local reminder instead of pinning or messaging yourself. Works even if the other side deletes the message (the local preview and IDs remain).

### SendGuard - avoid wrong-account and work-chat mistakes

- **Account badges:** give each account a custom short label and color; the badge and color appear in the chat list, send field, and forwarding UI so you can tell accounts apart at a glance. **Example:** work - blue, personal - green, test - red.
- **Work chat confirmation:** mark any chat as a work chat; before files or forwards are sent there, SAGA asks for confirmation (single or multiple recipients) and shows the destination. **Example:** stop a forwarded personal file from going to a client chat. Account labels are also visible when forwarding from search results.

### Notification batching, tabs, and unread controls

- **Per-chat notification batching:** enable it for a noisy chat; after the first notification, further messages wait for a quiet period (default 30 seconds, adjustable 5-300) and are merged, with a maximum wait (default 180 seconds, adjustable 15-900). Direct calls, mentions, keyword notifications, replies to your messages, and your own messages bypass batching.
- **Folder and unread UI controls:** hide the "All chats" tab, hide notification counters or the app badge, choose whether already-checked filtered messages count toward unread badges, and control folder notification behavior. **Example:** collapse a busy group into a single summary notification while filtering spam copies.

### Message filters, shadow bans, and local hiding

**Where:** Settings -> SAGA Preferences -> Filters, message/chat context menus, and the filter editor.

- **Regex message filters:** create ordered filters (ICU regular expressions; optional case-insensitive and reversed/inverted matching) with quick-add from a message menu. Local filters hide matching messages per chat; **shared filters** apply across chats and can be imported/exported via clipboard or a link; filter sets can be exported, imported, or cleared.
- **Shadow ban:** quickly add or remove a user from a local shadow ban list; their messages are hidden locally without blocking them or telling them. **Hide from blocked users** controls the same behavior for users you block.
- **Explainability and control:** "Why hidden?" shows the exact reason (local block, shadow ban, dialog folder filter, or shared filter); show/hide filtered messages per chat; decide whether checked filtered messages count in unread badges.
- **Examples:** hide promo posts containing a recurring phrase, keep a list of spoiler keywords out of a study group, or maintain a shared filter set across accounts. Filters are local client-side logic; they do not change what other members see.

### Forwarding, search, bulk actions, and downloads

- **Remembered forward options:** forward options can be remembered as global defaults and per destination chat; presets are shown as a short label. **Example:** always forward to a given archive with your preferred options, while another chat keeps notifications.
- **AyuForward and rich sync:** when normal Telegram forwarding cannot carry a message or its media, SAGA can download and re-upload the content in the background with progress, chunk status, and a cancel action; rich content and media groups are handled too. Useful for expired/restricted media and bulk forwarding.
- **Bulk work with messages:** select loaded search results, forward selected search messages, bulk download/retry/stop trackable sets, and remember forward setups; **multi-select chats** in the chat list for bulk actions.
- **Download organization:** optionally save downloads into per-topic folders and/or per-type folders (Images, Videos, Audio, Documents/PDF, Archives), with safe path sanitization that strips control/bidi characters and avoids reserved Windows names. **Example:** keep a course group's files organized by topic and type.

### Chat lock, streamer mode, and privacy helpers

- **Chat lock (PIN):** set a local PIN (4-64 characters) to protect selected chats or all chats; a protected chat is masked in previews and opening it asks for the PIN, with retry throttling after wrong attempts. **Example:** hand your unlocked PC to someone without exposing a private chat.
- **Streamer Mode:** toggles OS-level capture exclusion for SAGA windows (supported capture tools see a hidden/blank window rather than private chats); available from Settings and optionally the tray. Use it before sharing your screen in a call or stream.
- **Local passcode / app lock:** use Telegram's local passcode and lock-screen controls for the whole app; SAGA integrates its protected-profile and emergency panels with the lock screen.

### Translation: built-in message translation and SAGA's own locale

- **Translate messages:** choose provider **Telegram**, **Google**, **Yandex**, or **Native** in General -> Translation Provider; translator results are cached and provider requests use the app's proxy settings. **Example:** translate an incoming foreign-language message in place without copying it to a browser. macOS uses system translation support where available.
- **Own SAGA translations:** overlay packs translate the SAGA-specific strings (the ayu_* and lng_saga_* keys absent from official Telegram packs). Validated Russian is bundled offline, and updated packs are pulled from the [l10n branch](https://github.com/BlindMaster24/SAGA/tree/l10n) with revision checks, SHA-256 validation, bounded sizes, and atomic fallback - updates do not require a new app release. See [docs/ayu-translations.md](docs/ayu-translations.md).

### Message shots and customisation

- **Message Shot:** select one or more messages and create a clean rendered image instead of a raw screenshot. Choose the theme (default or Telegram theme), background, date, reactions, header decorations, colorful replies, and reveal/hide spoilers; copy it or save it, and optionally send as a sticker. **Example:** share a quote without revealing surrounding chats or your desktop.
- **Appearance and layout:** app icon, square/circle avatar corners, single corner radius for forums, message bubble radius, **wide message multiplier** for ultrawide monitors, custom regular and monospace fonts, translucent deleted messages, custom deleted/edited marks (text, trash/cross/eye icons, or icons instead of words), remove message tail, simple/colorful replies, hide side Share button, adaptive/colorful covers, Material 3 switches, notification badge appearance, and a watermark option.
- **Menus, fields, drawer, tray:** choose each context-menu item as **Hidden**, **Shown**, or **Extended** (Extended appears while holding Ctrl/Shift on right-click); show/hide message field buttons (attach, commands, TTL, emoji, voice, gift, AI editor), attach/emoji popups; choose drawer entries (profile, contacts, calls, Saved Messages, bots, new group/channel, night mode, read toggles, Ghost Mode, Streamer Mode) and tray toggles.
- **Chat and content comfort:** per-chat-type reaction visibility (channels/groups/private chats), channel bottom button behavior (hide/mute/discuss), quick admin shortcuts, no greeting sticker, optional confirmations for stickers/GIFs/voice/round videos, unlimited recent stickers, only added emoji/stickers, show Peer ID / DC (hidden, Telegram API format, or Bot API format), show message seconds, filter Zalgo, improve link previews, disable notification delay, hide ads, disable stories, disable custom backgrounds, hide premium statuses, collapse/hide similar channels and their tab, disable open-link warning, spoof WebView as Android, bigger window, increase WebView height/width, and crash-report prompt control.
- **Advanced profile protection ("Double Bottom") and emergency rules:** optional protected profile sets with master and per-set passcodes, encrypted profile vaults, per-account keyring/storage plans, optional separate Mini App storage, and profile migration. From the protected-profile lock screen, emergency rules can be reviewed with a master passcode: reset selected accounts, reset all accounts, remove this installation, and end selected or all other sessions/devices under safe-set/emergency passcodes, with journal and recovery records. This is an advanced setup step offered before launch; users who do not need it continue without setup and the normal client flow stays unchanged.

### What stays optional and conservative

Telegram login, messages, calls, media, folders, and the normal Telegram Desktop interface remain the foundation. Accessibility is built in; privacy and power features are opt-in or can be ignored, and the planned AI/MCP automation layer is disabled by default and will require explicit permission. SAGA never bundles hidden telemetry, never turns on extra features just to advertise them, and documents each feature's trade-offs instead of promising magic: Ghost Mode only controls what this client sends, local archive data lives on your device, and backup/transfer passwords are your responsibility.

## Downloads

Prebuilt binaries are published on the [**Releases**](https://github.com/BlindMaster24/SAGA/releases) page. Follow release news in the [SAGA / SleepyGram channel](https://t.me/sleepy_gram).

| Platform | Architecture | Package |
| :--- | :--- | :--- |
| **macOS** | Apple Silicon (arm64) | SAGA-macos-arm64.dmg (DMG installer; ZIP also published) |
| **Linux** | 64-bit (x86_64) | SAGA-linux-x64.tar.xz |
| **Windows** | 64-bit (x86_64) | SAGA-windows-x64.zip |

<details>
<summary><strong>macOS first-launch note (Gatekeeper)</strong></summary>

Open the DMG, drag **SAGA** into **Applications**, and launch it from there. If macOS asks for approval on first launch, use **System Settings -> Privacy & Security -> Open Anyway** for the copy downloaded from this repository. See [Apple Support](https://support.apple.com/en-us/102445).

</details>

## Compatibility and migrations

SAGA has its own application identifiers while supporting clean migrations from AyuGram and SleepyGram:

- **Own application identity:** `com.blindmaster24.saga` for the macOS bundle and Linux desktop/D-Bus/metainfo files, `BlindMaster24.SAGA` for the Windows AppUserModelID and UWP identity, and a new Windows installer AppId.
- **Automatic profile migration:** when SAGA starts in its default data directory and has no `tdata` yet, it moves `tdata` from a legacy `SleepyGram Desktop` or `AyuGram Desktop` directory into `SAGA Desktop` (`SleepyGramDesktop` / `AyuGramDesktop` into `SAGADesktop` on Linux). SleepyGram is checked first: if both legacy directories exist, SleepyGram is migrated and AyuGram stays untouched. After a successful move the old directory is removed; on failure the source data is preserved. Custom or portable working directories are not migrated automatically.
- **Existing data formats:** migrated SleepyGram profiles keep working because SAGA keeps the legacy preference namespaces (`sleepygram.*`, `sleepy-preferences`), archive/profile markers, and encryption contexts used by those profiles. AyuGram profiles bring their `ayu_settings.json` and `ayu_*` preferences inside `tdata`.
- **Settings transfer:** new exports use `SAGA.settings`; import accepts both `SAGA.settings` and legacy `SleepyGram.settings`. AyuGram did not have a separate settings transfer format, so its settings migrate with the profile.
- **Links:** new links use `tg://sagasettings` and `https://t.me/sagaSettings?s=...`; legacy `sleepysettings`, `ayusettings`, `sleepySettings`, `ayuSettings`, and `exteraSettings` links are accepted and redirected to `tg://sagasettings`.
- **Attribution:** historical attribution to Telegram Desktop and the AyuGram/SleepyGram community remains in [LEGAL](LEGAL) and acknowledgements.

## Build from source

Platform guides are in [docs/](docs/):

- [macOS](docs/building-mac.md)
- [Linux](docs/building-linux.md)
- [Windows](docs/building-win.md)

For the automated build, release, signing and troubleshooting pipeline, see [Release and CI guide](docs/releasing.md) and [.github/ci/README.md](.github/ci/README.md).

## Contributing

SAGA is open to everyone who wants to make Telegram more usable and accessible. Contributions from blind and low-vision users, screen-reader testers, sighted developers, translators, and AI-assisted contributors are all welcome. You do not need to use AI; if you do, disclose it and verify the result. Accessibility reports and fixes are first-class contributions, not an afterthought.

1. Search existing issues and choose the appropriate **[Issue Form](https://github.com/BlindMaster24/SAGA/issues/new/choose)** when reporting a bug or requesting a feature.
2. Read [CONTRIBUTING.md](.github/CONTRIBUTING.md), [AGENTS.md](AGENTS.md), and [SECURITY.md](.github/SECURITY.md) before sending a pull request.
3. Open pull requests against dev and describe how you tested the change. Accessibility checks belong with new UI features.
4. Keep the SAGA identifiers and migration compatibility listed above intact and do not make visible UI changes for accessibility without discussing them first.

## For AI agents and contributors

Project-local agent instructions live in [AGENTS.md](AGENTS.md), reusable skills in [.opencode/skills/](.opencode/skills/telegram-accessibility/SKILL.md), and project commands in [.opencode/commands/](.opencode/commands/ci-check.md). Anyone contributing can use them; maintainer-only release/signing actions still require repository admin access and the protected release environment.

- Use the [accessibility skill](.opencode/skills/telegram-accessibility/SKILL.md) for any keyboard, screen-reader or UI Automation work.
- Use the [release skill](.opencode/skills/saga-release/SKILL.md) before touching versions, workflows, signing or releases.
- Use the [task-records guide](tasks/README.md) and [task workflow skill](.opencode/skills/saga-tasks/SKILL.md) for non-trivial investigations and features, and record evidence in `tasks/YYYY/MM/DD/slug.md`.
- **Always verify external facts online** - current dependency versions, action tags, GitHub/Apple/Qt/TL documentation, and issue/PR status change often. Re-check before relying on memory, and record sources in the task report.

## Acknowledgements and license

SAGA is built on [Telegram Desktop](https://github.com/telegramdesktop/tdesktop) and continues work from the AyuGram/SleepyGram community. It is not an official Telegram application.

Licensed under [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) with the OpenSSL exception; see [LICENSE](LICENSE) and [LEGAL](LEGAL) for full attribution and licensing details.
