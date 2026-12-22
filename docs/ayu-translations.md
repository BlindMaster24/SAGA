# Ayu translations

SleepyGram ships its own translations for the SleepyGram strings
(`ayu_*` and `lng_sleepy_*`) that upstream Telegram language packs do not
contain. The English source remains in
`Telegram/Resources/langs/lang.strings`. Localized values live in
`Telegram/Resources/langs/ayu/<locale>.json` and are validated before every
build.

## Architecture

- `Telegram/Resources/langs/ayu/index.json` lists canonical locale ids,
  aliases, and the plural categories each locale needs.
- Each locale file is a flat JSON object mapping final TDesktop keys
  (for example `ayu_GhostModeEnabled` or `ayu_FiltersSheetNewFilters#few`)
  to UTF-8 text. Values use TDesktop tag placeholders (`{count}`, `{item}`)
  and Qt `%1` arguments where the English source uses them.
- Bundled files are compiled into the application through
  `Telegram/Resources/qrc/ayu/ayu.qrc`. They work offline, immediately after
  installation, and remain the fallback whenever a remote pack is missing or
  invalid.
- `Lang::Instance` has an explicit overlay layer. Overlay values take
  precedence in `getValue` and plural checks, but are not written into
  `_nonDefaultValues`, serialized state, or `tdata` cloud-pack cache. Cloud
  language packs and their updates cannot overwrite `ayu_*` translations.
  The overlay provider runs during language restore and switches before
  language-change notifications, so the UI never flashes English for a
  cached overlay.
- `Telegram/build/ayu_languages.py` validates source locales and can publish
  the content-addressed channel used by remote updates.

## Validation

The build target `AyuLanguagesCheck` runs
`python3 Telegram/build/ayu_languages.py --root .` when Python is available.
The same check runs in the `Ayu translations` GitHub Actions workflow.
It rejects:

- unknown locale ids, aliases, keys, or missing locale files;
- duplicate JSON keys, UTF-8 BOM, empty/control-character values;
- missing non-plural keys or missing required plural categories;
- placeholder mismatches (`{name}` and `%N`) or legacy `%1$s` markers;
- non-string values and oversized packs.

To add a locale, create `Telegram/Resources/langs/ayu/<locale>.json`, add it
to `index.json` and `ayu.qrc`, and fill every key plus the configured plural
forms. Run:

```bash
python3 Telegram/build/ayu_languages.py --root .
python3 Telegram/build/test_ayu_languages.py
```

## Remote updates

On startup, once every 12 hours, and when switching languages, SleepyGram
checks the manifest from (in order):

1. `https://raw.githubusercontent.com/slpkbt/SleepyGram/l10n/ayu/manifest.json`
2. `https://cdn.jsdelivr.net/gh/slpkbt/SleepyGram@l10n/ayu/manifest.json`

The installed application requests the manifest with `If-None-Match` when
it has an ETag. Manifest schema 1 contains:

```json
{
  "schema": 1,
  "revision": 1734790000000,
  "source": "git-sha",
  "generatedAt": "2026-12-21T19:00:00Z",
  "locales": {
    "ru": {"sha256": "<64 lowercase hex>", "size": 41075}
  }
}
```

Rules enforced by the client:

- a manifest with a lower `revision` than the stored state is ignored;
- pack URLs are derived only as `packs/<sha256>.json` relative to the
  configured mirror; manifests cannot redirect to arbitrary hosts or paths;
- downloads are capped at 64 KiB for a manifest and 256 KiB for a pack;
- the pack size and SHA-256 must match the manifest exactly;
- the JSON pack goes through the same key/tag/placeholder validation, but
  unknown SleepyGram keys from newer app versions are ignored;
- a failed pack download never replaces the previous working state. The new
  manifest is committed only after its pack is validated and written;
- pack and state files are written with `QSaveFile` into
  `tdata/ayu/languages`, so portable copies keep their cache and a crash
  cannot leave a half-written file. Packs are content-addressed and immutable;
- remote values only overlay `ayu_*` keys; bundled Russian values fill any
  key missing from a remote pack.

No translation request runs unless the app is started; network errors use
exponential backoff up to the normal check interval and never block the UI.
Proxy settings use the application's existing proxy configuration.

## Publishing flow

`.github/workflows/ayu-translations.yml` runs on pushes to `dev` that touch
translation files (and on pull requests for validation). On `dev`, after
tests and validation pass, it publishes:

```text
l10n branch
  ayu/manifest.json
  ayu/packs/<sha256>.json
```

The publisher preserves old content-addressed packs, increments the manifest
revision monotonically, and pushes only when the manifest or packs change.
Edit the locale JSON in Git, merge to `dev`, and clients pick up the update
on their next manifest check without a new application release.

## Verification

- Python: `python3 Telegram/build/test_ayu_languages.py` covers validation
  failures and manifest publishing.
- Application self-test: run the Debug binary with
  `TDESKTOP_TEST_AYU_TRANSLATIONS=1` (and optionally an evidence directory in
  `TDESKTOP_TEST_EVIDENCE_DIR`). It checks catalog resolution, the bundled
  Russian pack, overlay precedence/isolation, manifest/state validation, and
  a fake-transport update flow including ETag/304, SHA rejection, stale
  revisions, atomic cache files, and reload from cache.
- Manual check: switch between Russian and English, open SleepyGram settings
  and Ghost Mode, edit a locale file and verify a published update appears
  after a manifest check, then corrupt a cached pack and confirm fallback.
