# SAGA Desktop feature guide

This document is the broader feature reference for SAGA Desktop. Accessibility is the foundation, but SAGA is **more than an accessibility project**: it is a privacy-, archive-, security-, and productivity-focused Telegram Desktop fork with its own optional tools and translation layer.

The full Telegram Desktop client remains underneath: chats, folders, media, calls, stories, and Telegram features work normally. Accessibility is part of the baseline. Other tools are opt-in or individually configurable, mostly under **Settings -> SAGA Preferences** (also opened by `tg://sagasettings`) in **General**, **Appearance**, **Chats**, **Ghost Mode**, **Filters**, and **Tools**, as well as context menus, the drawer, tray, lock screen, and pre-launch profile setup.

See the [README features tour](../README.md#features) for the full walkthrough with examples.

## Quick feature map

| Area | Feature | Where to enable/use | Default / opt-in | Why / example |
| :--- | :--- | :--- | :--- | :--- |
| Accessibility | Screen-reader Provider layer, keyboard navigation, accessible painted lists/menus | Built in | Baseline, always on | NVDA/JAWS/Narrator speech, names, states, focus, and actions on emoji, reactions, stories, forwarding, PeerList and other painted controls. |
| Privacy | Ghost Mode (hide receipts, stories, online, typing/upload) | Settings -> Ghost Mode, drawer/tray, shortcut | Opt-in toggle | Read a chat without sending blue ticks or appearing online. |
| Privacy | Ghost exceptions, per-chat read receipt policy and exclusions | Settings -> Ghost Mode; chat/message menus | Opt-in configuration | Keep normal receipts in one family chat while hiding them elsewhere; online stays hidden for the whole account and story views are unaffected by exceptions. |
| Privacy | Schedule Messages, Send Without Sound, Read on Interact, Story Ghost alert | Settings -> Ghost Mode | Opt-in options | Send messages through scheduled delivery without appearing online; mark read only when you reply/react. |
| Local archive | Save Deleted Messages and Save Edits History | Settings -> Tools and message/chat menus | Opt-in | Keep a message you already saw after recall, or compare what an edited post used to say. |
| Local archive | Local archive search, SQLCipher database, encrypted export/import (password >= 8) | Settings -> Tools -> Archive and Transfer | Manual / configured | Search saved deleted/edited messages by text, date and type; back up selected archive text with a password. |
| Local archive | Account Transfer wizard | Settings -> Tools -> Archive and Transfer | Manual | Moves settings and encrypted archive text to another PC; never exports login credentials; sign in on destination by QR and import. |
| Local archive | Offline history snapshots and local read/online markers | Chat view / local storage | Configured | Read archived text and attachment manifest when live history is unavailable; show local read times when Telegram does not provide them. |
| Productivity | Reply Later reminders (presets, custom time, snooze, list) | Message context menu -> Reply Later | Per-message opt-in | Remember a request "tomorrow morning" with a local reminder. |
| Safety | SendGuard account labels/colors and work-chat confirmations | Account badge box, chat menu | Configured per account/chat | Colored labels distinguish accounts in send/forward UI; extra confirmation before sending files or forwarding to a work chat. |
| Notifications | Per-chat NotifyBatch batching | Per-chat notification/context controls; quiet/max wait settings | Per-chat opt-in | Quiet window default 30 s (5-300), max wait default 180 s (15-900); mentions, calls, keywords, replies and own messages bypass. |
| Filtering | Regex message filters, shared filters, exclusions, shadow ban, unread badge control | Settings -> Filters; message/chat menus | Opt-in | Hide spam by regex, shadow-ban locally, import/export filters via clipboard or URL, and see why a message was hidden. |
| Forwarding / bulk | Forward presets, AyuForward rich sync, search multi-select, multi-dialog actions, bulk download | Forward dialogs, search results, chat list | Configured/use-time | Remember options per destination; re-upload restricted media with progress/cancel; act on many messages or chats. |
| Downloads | Organize downloads by topic and/or type | Settings -> Downloads options | Opt-in | Save files into per-topic and per-type folders (Images, Videos, Audio, Documents/PDF, Archives) with safe names. |
| Protection | Chat Lock PIN (4-64 chars), whole-chat/all-chat locking | Chat menu / unlock dialog | Opt-in | Mask and lock private chats behind a local PIN with retry throttling. |
| Protection | Streamer Mode (OS capture exclusion) | Settings / tray toggle | Opt-in toggle | Hide SAGA windows from supported screen-capture tools during a stream or call. |
| Translation | Message translation providers: Telegram, Google, Yandex, Native | Settings -> General -> Translation Provider | Selectable provider | Translate incoming messages in place with caching and app proxy support. |
| Translations | Own validated SAGA locale packs, bundled Russian + auto-updated l10n branch | Automatic; [translation docs](ayu-translations.md) | Bundled + optional updates | Translates string keys absent from official Telegram packs; manifest revision, SHA-256 and atomic fallback. |
| Rendering | Message Shot with theme, background, date, reactions, spoilers and header options | Message menu / settings | Per-use | Share a message as a clean image without exposing surrounding chats or desktop. |
| Customization | Fonts, bubble radius/shape, wide message multiplier, marks, menus, field buttons, drawer/tray, reactions/confirmations, content toggles | Settings -> Appearance / Chats / General / Tools | Individual toggles | Tailor layout for wide screens, hide counters or unwanted controls, tune reactions and confirmations, disable ads/stories/custom backgrounds/premium statuses/similar channels, resize WebView, filter Zalgo, etc. |
| Advanced protection | "Double Bottom" protected profiles and emergency rules | Pre-launch setup; protected-profile lock screen | Optional advanced setup | Master and per-set passcodes, encrypted vaults/keyring and account storage, optional separate Mini App storage; emergency panel can reset selected/all accounts, remove installation, and end sessions under emergency/safe-set passcodes with journal/recovery records. |

## Detailed highlights

### Accessibility

The Qt accessibility Provider layer (`Telegram/SourceFiles/ui/accessibility/accessibility.{h,cpp}`) supplies roles, names, states, values, selection, actions, and focus/structure events for painted Telegram controls. Migrated surfaces include emoji/reactions panels, reaction strips, stickers/GIFs, stories, multi-select forwarding, PeerList, discrete sliders, tab bars and painted menus. NVDA, JAWS and Windows Narrator are the main Windows targets; keyboard navigation is required everywhere.

Examples and verification: [accessibility plan](accessibility-plan.md), [implementation notes](accessibility-implementation.md), [journeys](accessibility-journeys.md), [upstream review](accessibility-upstream.md). Accessibility changes must not remove or hide visible functionality without maintainer approval.

### Ghost Mode

Global or per-account Ghost Mode hides read messages, story views, online packets, typing/upload progress, and optionally sends you offline automatically. "Remember Ghost Read" stores local read markers; "Read on Interact" marks a chat read when you send/reply/react rather than when you open it; "Schedule Messages" uses delayed sending (~12 seconds, longer for media) to avoid online presence; "Send Without Sound" has Never / When using Ghost Mode / Always; "Story Ghost Mode Alert" suggests enabling Ghost before opening a story.

Ghost exceptions select chats and folders where receipts and typing/upload progress are sent normally while Ghost Mode is on. Browsing a folder tab to choose exceptions does not mark the folder read; online stays hidden for the whole account; story views are unaffected; per-chat receipt choices take priority. Per-chat policies: Inherit account / Read Locally / Send Receipts; per-chat exclusions: use default / don't read / always read / don't type / always type. Drawer and tray can expose Ghost Mode and read toggles. Shift-click a Ghost option to lock it during Ghost Mode toggling.

Ghost Mode only controls what this client sends to Telegram. It does not control other people's devices or what Telegram stores server-side. Use Scheduled Messages only on reliable networks.

### Local archive, backups and transfer

- Save Deleted Messages keeps messages you saw locally after they are recalled (per-chat Inherit/On/Off, optional bot dialogs, translucent markers, "Delete keep locally", clear/view deleted).
- Save Edits History keeps previous revisions; compare old/new revisions and search edited messages.
- Local archive search queries saved deleted and edited messages by text, date range and type; data lives in the local encrypted archive database (SQLCipher-backed `ayu/data` storage).
- Encrypted archive backup exports archive records to a password-protected file (minimum 8 characters); import checks account binding, password, integrity and skips duplicates.
- Account Transfer exports settings JSON plus encrypted archive text only; it never exports passwords, sessions or authorization data. On the destination PC: install SAGA, sign in again (QR), then import both files from Settings -> SAGA Preferences -> Tools -> Archive and Transfer.
- Offline history snapshots store message text and attachment manifests for cases when a chat cannot be loaded live; unavailable chats explicitly show archived text.
- Local read/online markers (Spy options) keep local read dates and last-online hints where Telegram does not supply them.

Archive capture requires SAGA to be running and the relevant saving option enabled when the message is visible/edited/deleted; password and exported backup custody are the user's responsibility.

### Reply Later

Message menu -> Reply Later offers **In one hour**, **This evening**, **Tomorrow morning**, or a custom date/time. Reminders are stored locally per account/peer/topic/message with preview, due time, snooze, open-original and remove actions. The reminder stays usable even if the remote message is later deleted.

### SendGuard

Each account can have a short custom label and color badge shown in chat lists, send fields and forwarding UI. Any chat can be marked as a work chat; sending files or forwarding to it asks for confirmation, including multiple-recipient confirmation. Useful when work and personal accounts have similar names or avatars.

### Notifications and unread

NotifyBatch is enabled per chat. The quiet window defaults to 30 seconds (clamped 5-300); maximum wait defaults to 180 seconds (clamped 15-900); bursts are merged into a follow-up notification. Calls, mentions, keyword overrides, replies to your messages and your own messages bypass batching. Folder/UI controls include hiding the All Chats tab, hiding notification counters/app badge, controlling whether already-checked filtered messages count toward unread badges, and folder notification behavior.

### Filters, shadow bans and hiding

Filters use ICU regular expressions, with optional case-insensitive and reversed/inverted matching, and quick-add from the message menu. Local filters apply per chat; shared filters apply across chats and can be imported/exported from the clipboard or a link, published and cleared. Shadow ban hides a user's messages locally without blocking or notifying them; Hide from blocked users does the same for blocked users. "Why hidden?" reports the exact cause (local block, shadow ban, dialog folder filter, shared filter). Filtered messages can be shown/hidden per chat, and only messages already checked by filters are excluded from unread counting. Examples: block recurring promo patterns, study-group spoiler keywords, or share a filter set between accounts.

### Forwarding, search, bulk actions and downloads

Forward options can be remembered globally and per destination, shown as a short preset label. AyuForward/AyuSync downloads and re-uploads media/content when ordinary Telegram forwarding cannot carry it (expired/restricted media, rich content, media groups), showing chunk progress and supporting cancellation. Search results can be multi-selected and forwarded in bulk; chat lists support multi-dialog actions; bulk download has start/stop/retry/limit progress controls. Downloads can be organized into per-topic and per-type folders (Images, Videos, Audio, Documents/PDF, Archives) with path sanitization against control/bidi characters and reserved Windows names.

### Chat lock, Streamer Mode and local protection

Chat lock sets a local 4-64 character PIN for selected chats or all chats; protected chats are masked in previews and opening asks for the PIN with throttling after wrong attempts. Streamer Mode toggles OS-level capture exclusion on SAGA windows; supported capture tools see hidden content. Telegram's local passcode and lock screen provide whole-app locking.

### Translation providers and SAGA locale packs

Select Telegram, Google, Yandex or Native translation provider in Settings -> General -> Translation Provider; results are cached and requests follow the app proxy configuration. macOS can use system translation where available. SAGA-specific strings (`ayu_*` and `lng_saga_*`) are translated through an overlay provider: validated Russian is bundled offline; updates are fetched from the `l10n` branch with manifest revision checks, bounded sizes, SHA-256 verification, content-addressed packs, atomic `QSaveFile` writes, and fallback to bundled values. See [docs/ayu-translations.md](ayu-translations.md) and [docs/releasing.md](releasing.md).

### Message Shot and customization

Message Shot renders selected messages as an image with selectable theme, background, date, reactions, header decorations, colorful replies, and hidden/revealed spoilers; copy, save, or send as a sticker. Customization includes app icon, avatar corners, single forum corner radius, bubble radius, wide message multiplier, regular/monospace fonts, translucent deleted messages, deleted/edited marks (text or icons), removing message tails, quote/reply styling, hiding the side Share button, adaptive covers, MD3 switches, notification badge look, and watermark.

### Double Bottom protected profiles and emergency rules

Double Bottom is an optional pre-launch protected-profile setup with a master passcode and first-set passcode, account sets, encrypted profile vaults, account keyring/storage plan, profile migration, and an option to start with separate Mini App storage. On the protected-profile lock screen, emergency rules can be viewed/edited after master-passcode entry: reset selected accounts, reset all accounts, remove this installation, and end selected/all other remote sessions under emergency passcode and safe-set/emergency passcodes. Rules are verified before saving, changes require explicit confirmation, and journal/recovery/removal cleanup paths protect state transitions. This is advanced setup and can be declined with "Continue without setup".

## Where the code lives

| Path | Contents |
| :--- | :--- |
| `Telegram/SourceFiles/ui/accessibility/` | Provider layer, factory, routing and accessibility tests integration. |
| `Telegram/SourceFiles/ayu/ayu_settings.{h,cpp}`, `ayu/data/ghost_read_state.h`, `ayu/ui/settings/settings_ayu.cpp` | Ghost Mode settings, exceptions, per-chat policies and local read state; API/data hooks and message/chat menus apply them. |
| `Telegram/SourceFiles/ayu/data/` | `ayu_database`, `messages_storage`, archive backup, SQLCipher, archive snapshot vault, ghost read state. |
| `Telegram/SourceFiles/ayu/features/reply_later/` | Local reminders, presets, snooze and list UI. |
| `Telegram/SourceFiles/ayu/features/send_guard/` | Account labels/colors, work-chat flags and confirmation logic. |
| `Telegram/SourceFiles/ayu/features/notify_batch/` | Per-peer notification batching and bypass rules. |
| `Telegram/SourceFiles/ayu/features/filters/` | Regex filter controller, cache, import/export and hiding rules. |
| `Telegram/SourceFiles/ayu/features/forward/` | Forward preferences, AyuForward/AyuSync and rich forwarding. |
| `Telegram/SourceFiles/ayu/features/downloads/` | Topic/type download folder organization and path sanitization. |
| `Telegram/SourceFiles/ayu/features/chat_lock/` | PIN rules, protected chats, lock/unlock dialogs. |
| `Telegram/SourceFiles/ayu/features/streamer_mode/` | Platform capture-exclusion implementations. |
| `Telegram/SourceFiles/ayu/features/translator/` | Telegram/Google/Yandex/Native translation providers and cache. |
| `Telegram/SourceFiles/ayu/features/message_shot/` | Message rendering/theming pipeline. |
| `Telegram/SourceFiles/ayu/features/profile_sets/` and `ayu/features/emergency_actions/` | Protected profiles, vaults/keyring, migration, emergency rules/actions/removal helpers. |
| `Telegram/SourceFiles/ayu/ui/settings/` | SAGA Preferences pages (general, appearance, chats, ghost, filters, tools). |
| `Telegram/Resources/langs/ayu/`, `Telegram/build/ayu_languages.py` | Bundled and auto-updated translation catalogs/validators. |

Related documents: [README](../README.md), [translation guide](ayu-translations.md), [release and CI guide](releasing.md), [signed updates](signed-updates.md), [accessibility plan](accessibility-plan.md), [contributing guide](../.github/CONTRIBUTING.md).
