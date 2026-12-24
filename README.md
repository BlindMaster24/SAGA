<div align="center">
  <img src="Telegram/Resources/art/saga_1024.png" alt="SAGA Desktop" width="144" />

  <h1>SAGA Desktop</h1>

  <p>
    <strong>An accessibility-first, privacy-focused Telegram Desktop client built with and for blind and low-vision users.</strong><br />
    Everyday Telegram with NVDA, JAWS, and Narrator support, optional Ghost Mode and local tools, and a customizable interface for everyone.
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

SAGA is built on [Telegram Desktop](https://github.com/telegramdesktop/tdesktop) and continues the SleepyGram/AyuGram lineage. Our goal is parity in independence: features in the official Telegram Desktop client, including the newest official-only additions, should actually work with a screen reader in SAGA too: controls, labels, states, focus movement, and actions must be operable, not merely listed in the menu. We also learn from modern clients such as [Unigram](https://github.com/UnigramDev/Unigram), while keeping Telegram Desktop as the technical foundation. SAGA is independent and unofficial and is not affiliated with Telegram or Unigram. Blind and low-vision contributors use modern AI-assisted development where it helps us audit Telegram Desktop, close accessibility gaps, write tests, and ship features faster, while people review and verify the results.

### Why SAGA is a fork, not only upstream pull requests

Official Telegram Desktop is developed by Telegram on its own roadmap and does not include SAGA's features. Ghost Mode with per-chat and folder exceptions, the local anti-recall archive, Reply Later reminders, auto-updated community translations, and the client accessibility Provider layer for painted lists and menus are not in the official client and are not planned to appear there. If official Telegram already provided them, this fork would make no sense. The author does not send changes upstream and does not wait for upstream review. SAGA develops, tests, and ships these optional features independently. Example: a focused accessibility fix or privacy option reaches users here now instead of waiting for an upstream PR that is not part of the plan.

**Accessibility is the baseline; everything else is optional.** Extra features such as Ghost Mode, Reply Later, local history, own translations, and future AI-agent/MCP automation are opt-in or easy to ignore. No one is forced to use extra features. If you do not want an integration, leave it off: planned MCP support, if it is added, will be **disabled by default** and require explicit permission so blind users can automate routine work while staying in control.

**We are glad to receive contributions** from blind and low-vision users, sighted developers and testers, and AI-assisted contributors. If something is harder to operate with a screen reader, or works in official Telegram or another client but not here, please tell us. Accessibility must not regress just to make a visual change look nicer.

**Own identity with migrations.** SAGA has its own application identifiers and data directory, and migrates existing AyuGram and SleepyGram profiles on first launch. Legacy preference namespaces, settings transfers, and links stay compatible. See [Compatibility and migrations](#compatibility-and-migrations) below.

## Features

- **Screen-reader accessibility** - semantic roles, names, states and actions for NVDA, JAWS and Windows Narrator, with keyboard navigation for painted lists, pickers, menus and forwarding flows. See the [accessibility docs](docs/accessibility-plan.md) and [.opencode/skills/telegram-accessibility/SKILL.md](.opencode/skills/telegram-accessibility/SKILL.md).
- **Ghost Mode and exceptions** - control read receipts, online status, typing/upload indicators and story views globally or per account, with chat and folder exceptions.
- **Anti-recall and edit history** - keep deleted messages, disappearing media and edit timelines locally.
- **Bulk operations** - select and forward large message sets, with remembered forward presets.
- **Everyday tools** - Reply Later reminders, SendGuard account labels and work-chat confirmation, notification batching, a virtual Mentions folder, and folder sorting/badge controls.
- **Customization** - fonts, streamer mode, local interface unlocks, built-in translation, and macOS Force Click previews and quick reactions.
- **Own translations** - Ayu strings are overlaid from validated bundled and auto-updated locale packs; English and Russian are included.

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

## For AI agents and maintainers

Project-local agent instructions live in [AGENTS.md](AGENTS.md), reusable skills in [.opencode/skills/](.opencode/skills/telegram-accessibility/SKILL.md), and project commands in [.opencode/commands/](.opencode/commands/ci-check.md).

- Use the [accessibility skill](.opencode/skills/telegram-accessibility/SKILL.md) for any keyboard, screen-reader or UI Automation work.
- Use the [release skill](.opencode/skills/saga-release/SKILL.md) before touching versions, workflows, signing or releases.
- Use the [task-records guide](tasks/README.md) and [task workflow skill](.opencode/skills/saga-tasks/SKILL.md) for non-trivial investigations and features, and record evidence in `tasks/YYYY/MM/DD/slug.md`.
- **Always verify external facts online** - current dependency versions, action tags, GitHub/Apple/Qt/TL documentation, and issue/PR status change often. Re-check before relying on memory, and record sources in the task report.

## Acknowledgements and license

SAGA is built on [Telegram Desktop](https://github.com/telegramdesktop/tdesktop) and continues work from the AyuGram/SleepyGram community. It is not an official Telegram application.

Licensed under [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) with the OpenSSL exception; see [LICENSE](LICENSE) and [LEGAL](LEGAL) for full attribution and licensing details.
