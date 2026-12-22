// This is the source code of SleepyGram for Desktop.
//
// We do not and cannot prevent the use of our code,
// but be respectful and credit the original author.
//
// Copyright @SleepyGram, 2026
#include "test/test_ayu_translations.h"

#include "base/basic_types.h"
#include "ayu/ayu_translations.h"
#include "lang_auto_counts.h"

#include <QtCore/QCryptographicHash>
#include <QtCore/QDateTime>
#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QTemporaryDir>
#include <QtCore/QTextStream>
#include <QtCore/qtenvironmentvariables.h>

#include <cstdio>
#include <cstdlib>
#include <memory>
#include <vector>

namespace Test {
namespace {

using namespace Ayu::Translations;

class FakeTransport final : public FetchTransport {
public:
	struct Request {
		QString url;
		QByteArray ifNoneMatch;
		int maxBytes = 0;
	};

	QHash<QString, FetchResult> responses;
	std::vector<Request> requests;

	void get(
			const QUrl &url,
			const QByteArray &ifNoneMatch,
			int maxBytes,
			FetchCallback done) override {
		requests.push_back({ url.toString(), ifNoneMatch, maxBytes });
		const auto i = responses.find(url.toString());
		if (i == responses.end()) {
			done(FetchResult{ .error = u"no fake response"_q });
		} else {
			done(*i);
		}
	}
};

[[nodiscard]] QByteArray JsonObject(const QJsonObject &object) {
	return QJsonDocument(object).toJson(QJsonDocument::Compact);
}

[[nodiscard]] QByteArray Sha(const QByteArray &data) {
	return QCryptographicHash::hash(
		data,
		QCryptographicHash::Sha256).toHex();
}

[[nodiscard]] QString OverlayValue(
		const Lang::Instance::Overlay &overlay,
		const char *key) {
	const auto i = overlay.find(QByteArray(key));
	return (i == overlay.end()) ? QString() : QString::fromUtf8(i->second);
}

void RunSelfTest() {
	auto failures = 0;
	auto checks = 0;
	auto lines = QStringList();
	const auto evidenceDir = qEnvironmentVariable("TDESKTOP_TEST_EVIDENCE_DIR");
	if (!evidenceDir.isEmpty()) {
		QDir().mkpath(evidenceDir);
	}
	auto logFile = QFile(
		evidenceDir.isEmpty()
			? QString()
			: evidenceDir + u"/ayu_translations_test_log.txt"_q);
	const auto logOpened = !logFile.fileName().isEmpty()
		&& logFile.open(QIODevice::WriteOnly | QIODevice::Truncate);
	const auto note = [&](const QString &line) {
		lines.push_back(line);
		const auto utf8 = line.toUtf8() + '\n';
		std::fwrite(utf8.constData(), 1, utf8.size(), stdout);
		std::fflush(stdout);
		if (logOpened) {
			logFile.write(utf8);
			logFile.flush();
		}
	};
	const auto check = [&](const QString &name, bool ok, const QString &detail = {}) {
		++checks;
		if (!ok) {
			++failures;
		}
		note((ok ? u"TEST_RESULT: PASS "_q : u"TEST_RESULT: FAIL "_q)
			+ name
			+ (detail.isEmpty() ? QString() : (u" - "_q + detail)));
	};
	const auto stage = [&](const QString &name) {
		note(u"TEST_STEP: "_q + name);
	};

	stage(u"bundled catalog and locale resolution"_q);
	auto catalogError = QString();
	const auto catalog = LoadBundledCatalog(&catalogError);
	check(
		u"bundled catalog loads"_q,
		catalog.locales.contains(u"ru"_q),
		catalogError);
	check(
		u"bundled catalog has Russian plural forms"_q,
		catalog.locales.value(u"ru"_q).plural
			== QStringList({ u"one"_q, u"few"_q, u"many"_q, u"other"_q }));
	check(
		u"resolve exact language id"_q,
		ResolveLocale(catalog, u"ru"_q, u"ru"_q) == u"ru"_q);
	check(
		u"resolve base language id"_q,
		ResolveLocale(catalog, u"ru-RU"_q, u"ru"_q) == u"ru"_q);
	check(
		u"custom language id has no overlay"_q,
		ResolveLocale(catalog, u"#custom"_q, QString()).isEmpty());
	auto aliasedCatalog = Catalog();
	aliasedCatalog.locales.insert(u"pt"_q, Locale());
	aliasedCatalog.aliases.insert(u"pt-br"_q, u"pt"_q);
	check(
		u"resolve configured alias"_q,
		ResolveLocale(aliasedCatalog, u"pt-br"_q, QString()) == u"pt"_q);

	stage(u"bundled Russian pack validation"_q);
	auto packError = QString();
	auto knownKeys = 0;
	const auto packRaw = LoadBundledPack(u"ru"_q, &packError);
	check(u"bundled Russian pack exists"_q, packRaw.has_value(), packError);
	auto bundled = packRaw
		? ParsePack(*packRaw, true, &packError, &knownKeys)
		: std::nullopt;
	check(
		u"bundled Russian pack parses strictly"_q,
		bundled.has_value(),
		packError);
	check(u"bundled Russian pack has 473 keys"_q, knownKeys == 473,
		QString::number(knownKeys));
	check(
		u"bundled Russian value"_q,
		bundled
			&& OverlayValue(*bundled, "ayu_GhostModeEnabled")
				== u"Режим призрака включён"_q);
	check(
		u"bundled Russian plural value"_q,
		bundled
			&& OverlayValue(*bundled, "ayu_FiltersSheetNewFilters#few")
				== u"**{count}** новых фильтра"_q);
	check(
		u"bundled Russian SleepyGram menu value"_q,
		bundled
			&& OverlayValue(*bundled, "lng_sleepy_preferences")
				== u"Настройки SleepyGram"_q);

	stage(u"pack rejection and forward compatibility"_q);
	check(
		u"placeholder mismatch is rejected"_q,
		!ParsePack(QByteArray("{\"ayu_BulkDownloadProgress\":\"broken\"}"), true, &packError));
	check(
		u"non-ayu key is rejected"_q,
		!ParsePack(QByteArray("{\"lng_cancel\":\"x\"}"), true, &packError));
	check(
		u"malformed value is rejected"_q,
		!ParsePack(QByteArray("{\"ayu_GhostModeEnabled\":\"{unknown}\"}"), true, &packError));
	check(
		u"empty pack is rejected"_q,
		!ParsePack(QByteArray("{}"), true, &packError));
	const auto futurePack = u"{\"ayu_GhostModeEnabled\":\"Будущее\",\"ayu_FutureKey\":\"future\"}"_q.toUtf8();
	auto futureError = QString();
	auto futureParsed = ParsePack(futurePack, false, &futureError);
	check(
		u"unknown future key is ignored remotely"_q,
		futureParsed && futureParsed->size() == 1
			&& OverlayValue(*futureParsed, "ayu_GhostModeEnabled")
				== u"Будущее"_q,
		futureError);
	check(
		u"unknown key is rejected in strict mode"_q,
		!ParsePack(futurePack, true, &futureError));
	check(
		u"legacy placeholder is rejected"_q,
		!ParsePack(QByteArray("{\"ayu_GhostModeEnabled\":\"%1$s\"}"), true, &futureError));
	check(
		u"percent placeholders are preserved"_q,
		ParsePack(
			QByteArray("{\"ayu_SettingsImportPreview\":\"%1 %2 %3 %4 %5\"}"),
			true,
			&futureError).has_value(),
		futureError);

	stage(u"Lang overlay semantics"_q);
	auto instance = Lang::Instance();
	auto providerValues = Lang::Instance::Overlay();
	const auto key = QByteArray("ayu_GhostModeEnabled");
	const auto keyIndex = tr::ayu_GhostModeEnabled.base;
	const auto pluralBase = tr::ayu_FiltersSheetNewFilters.base;
	const auto english = instance.getValue(keyIndex);
	instance.setOverlayProvider(
		[&](const QString &id, const QString &) -> Lang::Instance::Overlay {
			return (id == u"ru"_q)
				? providerValues
				: Lang::Instance::Overlay();
		});
	check(
		u"overlay key is known"_q,
		keyIndex != Lang::kKeysCount);
	providerValues[key] = u"Тест призрака"_q.toUtf8();
	providerValues["ayu_FiltersSheetNewFilters#few"] = u"**{count}** теста"_q.toUtf8();
	instance.switchToId({ u"ru"_q, u"ru"_q, u"ru"_q, u"ru"_q, u"ru"_q });
	check(
		u"overlay overrides language reset"_q,
		instance.getValue(keyIndex) == u"Тест призрака"_q);
	check(
		u"overlay marks plural non-default"_q,
		instance.isNonDefaultPlural(pluralBase));
	check(
		u"overlay is not serialized as a cloud override"_q,
		instance.getNonDefaultValue(key).isEmpty());
	instance.applyValue(key, QByteArray("cloud"));
	check(
		u"overlay wins over a cloud value"_q,
		instance.getValue(keyIndex) == u"Тест призрака"_q);
	check(
		u"cloud value stays separate"_q,
		instance.getNonDefaultValue(key) == u"cloud"_q);
	providerValues.clear();
	instance.refreshOverlay();
	check(
		u"cloud value reappears after overlay is cleared"_q,
		instance.getValue(keyIndex) == u"cloud"_q);
	instance.switchToId({ u"en"_q, QString(), QString(), u"English"_q, u"English"_q });
	check(
		u"English language clears Russian overlay"_q,
		instance.getValue(keyIndex) == english);
	providerValues[key] = u"Снова тест"_q.toUtf8();
	instance.switchToId({ u"ru"_q, u"ru"_q, u"ru"_q, u"ru"_q, u"ru"_q });
	check(
		u"language switch back restores overlay"_q,
		instance.getValue(keyIndex) == u"Снова тест"_q);

	stage(u"manifest and state validation"_q);
	const auto packForManifest = QByteArray("{\"ayu_GhostModeEnabled\":\"Manifest\"}");
	const auto manifestJson = JsonObject(QJsonObject{
		{ u"schema"_q, 1 },
		{ u"revision"_q, 42 },
		{ u"source"_q, u"test"_q },
		{ u"generatedAt"_q, u"2026-12-21T00:00:00Z"_q },
		{ u"locales"_q, QJsonObject{
			{ u"ru"_q, QJsonObject{
				{ u"sha256"_q, QString::fromLatin1(Sha(packForManifest)) },
				{ u"size"_q, packForManifest.size() },
			} },
		} },
	});
	auto manifestError = QString();
	auto manifest = ParseManifest(manifestJson, &manifestError);
	check(
		u"valid manifest parses"_q,
		manifest && manifest->revision == 42
			&& manifest->locales.value(u"ru"_q).size == packForManifest.size(),
		manifestError);
	check(
		u"bad schema is rejected"_q,
		!ParseManifest(
			QByteArray("{\"schema\":2,\"revision\":1,\"locales\":{}}"),
			&manifestError));
	check(
		u"bad SHA-256 is rejected"_q,
		!ParseManifest(
			QByteArray("{\"schema\":1,\"revision\":1,\"locales\":{\"ru\":{\"sha256\":\"bad\",\"size\":1}}}"),
			&manifestError));
	check(
		u"zero size is rejected"_q,
		!ParseManifest(
			QByteArray("{\"schema\":1,\"revision\":1,\"locales\":{\"ru\":{\"sha256\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\"size\":0}}}"),
			&manifestError));
	auto state = RemoteState();
	state.manifest = manifest.value_or(Manifest());
	state.etag = QByteArray("\"etag-42\"");
	state.lastCheck = 123456789;
	auto stateError = QString();
	const auto stateRoundTrip = ParseState(SerializeState(state), &stateError);
	check(
		u"state round-trips"_q,
		stateRoundTrip
			&& stateRoundTrip->manifest.revision == 42
			&& stateRoundTrip->etag == state.etag
			&& stateRoundTrip->lastCheck == state.lastCheck,
		stateError);

	stage(u"manager update flow and atomic cache"_q);
	auto tempDir = QTemporaryDir();
	check(u"temporary cache directory"_q, tempDir.isValid());
	const auto cacheDir = tempDir.filePath(u"languages"_q);
	const auto manifestUrl = QUrl(u"https://example.test/ayu/manifest.json"_q);
	const auto packForUpdate = u"{\"ayu_GhostModeEnabled\":\"Обновлённый режим\",\"ayu_FutureKey\":\"ignored\"}"_q.toUtf8();
	const auto updateSha = Sha(packForUpdate);
	const auto updateManifestBody = JsonObject(QJsonObject{
		{ u"schema"_q, 1 },
		{ u"revision"_q, 100 },
		{ u"source"_q, u"test"_q },
		{ u"generatedAt"_q, u"2026-12-21T00:00:00Z"_q },
		{ u"locales"_q, QJsonObject{
			{ u"ru"_q, QJsonObject{
				{ u"sha256"_q, QString::fromLatin1(updateSha) },
				{ u"size"_q, packForUpdate.size() },
			} },
		} },
	});
	const auto expectedEtag = QByteArray("\"etag-100\"");
	auto fake = std::make_unique<FakeTransport>();
	auto fakeRaw = fake.get();
	fake->responses.insert(
		manifestUrl.toString(),
		FetchResult{
			.status = 200,
			.body = updateManifestBody,
			.etag = expectedEtag,
		});
	fake->responses.insert(
		manifestUrl.resolved(QUrl(u"packs/"_q + QString::fromLatin1(updateSha) + u".json"_q)).toString(),
		FetchResult{ .status = 200, .body = packForUpdate });
	auto changed = 0;
	auto clock = qint64(1000000);
	auto manager = Manager(
		catalog,
		cacheDir,
		{ manifestUrl },
		std::move(fake),
		[&] { return clock; },
		[&] { ++changed; });
	Lang::GetInstance().switchToId(
		{ u"ru"_q, u"ru"_q, u"ru"_q, u"Russian"_q, u"Русский"_q });
	auto before = manager.overlayFor(u"ru"_q, u"ru"_q);
	check(
		u"manager starts with bundled translation"_q,
		OverlayValue(before, "ayu_GhostModeEnabled")
			== u"Режим призрака включён"_q);
	manager.checkNow();
	check(
		u"manager finished synchronously"_q,
		!manager.isChecking());
	check(
		u"manager parsed remote manifest"_q,
		manager.state().manifest.revision == 100,
		QString::fromUtf8(manager.lastError()));
	check(
		u"manager installed and applied remote pack"_q,
		OverlayValue(manager.overlayFor(u"ru"_q, u"ru"_q), "ayu_GhostModeEnabled")
			== u"Обновлённый режим"_q);
	const auto afterUpdate = manager.overlayFor(u"ru"_q, u"ru"_q);
	check(
		u"manager ignored future key"_q,
		afterUpdate.find(QByteArray("ayu_FutureKey")) == afterUpdate.end());
	check(
		u"overlay change callback fired once"_q,
		changed == 1,
		QString::number(changed));
	check(
		u"state file was written atomically"_q,
		QFile::exists(cacheDir + u"/state.json"_q));
	const auto packPath = cacheDir
		+ u"/packs/"_q
		+ QString::fromLatin1(updateSha)
		+ u".json"_q;
	check(u"pack file exists"_q, QFile::exists(packPath));
	check(
		u"pack cache content is exact"_q,
		[&] {
			auto file = QFile(packPath);
			return file.open(QIODevice::ReadOnly)
				&& file.readAll() == packForUpdate;
		}());

	fakeRaw->requests.clear();
	fakeRaw->responses[manifestUrl.toString()]
		= FetchResult{ .status = 304 };
	clock += 1000;
	manager.checkNow();
	check(
		u"304 sends ETag"_q,
		fakeRaw->requests.size() == 1
			&& fakeRaw->requests.front().ifNoneMatch == expectedEtag);
	check(
		u"304 does not download pack"_q,
		fakeRaw->requests.size() == 1);
	check(
		u"304 keeps translation"_q,
		OverlayValue(manager.overlayFor(u"ru"_q, u"ru"_q), "ayu_GhostModeEnabled")
			== u"Обновлённый режим"_q);

	fakeRaw->responses.clear();
	fakeRaw->requests.clear();
	const auto badBody = QByteArray("{\"ayu_BulkDownloadProgress\":\"broken\"}");
	const auto badSha = Sha(badBody);
	const auto badManifest = JsonObject(QJsonObject{
		{ u"schema"_q, 1 },
		{ u"revision"_q, 101 },
		{ u"locales"_q, QJsonObject{
			{ u"ru"_q, QJsonObject{
				{ u"sha256"_q, QString::fromLatin1(badSha) },
				{ u"size"_q, badBody.size() },
			} },
		} },
	});
	fakeRaw->responses.insert(
		manifestUrl.toString(),
		FetchResult{ .status = 200, .body = badManifest });
	fakeRaw->responses.insert(
		manifestUrl.resolved(QUrl(u"packs/"_q + QString::fromLatin1(badSha) + u".json"_q)).toString(),
		FetchResult{ .status = 200, .body = badBody });
	manager.checkNow();
	check(
		u"invalid pack is rejected"_q,
		!manager.lastError().isEmpty());
	check(
		u"failed update keeps previous revision"_q,
		manager.state().manifest.revision == 100,
		QString::number(manager.state().manifest.revision));
	check(
		u"failed update keeps previous translation"_q,
		OverlayValue(manager.overlayFor(u"ru"_q, u"ru"_q), "ayu_GhostModeEnabled")
			== u"Обновлённый режим"_q);
	check(
		u"failed update did not fire change callback"_q,
		changed == 1);

	fakeRaw->responses[manifestUrl.toString()] = FetchResult{
		.status = 200,
		.body = JsonObject(QJsonObject{
			{ u"schema"_q, 1 },
			{ u"revision"_q, 99 },
			{ u"locales"_q, QJsonObject{
				{ u"ru"_q, QJsonObject{
					{ u"sha256"_q, QString::fromLatin1(updateSha) },
					{ u"size"_q, packForUpdate.size() },
				} },
			} },
		}),
	};
	manager.checkNow();
	check(
		u"stale manifest does not downgrade state"_q,
		manager.state().manifest.revision == 100);

	clock += kDefaultUpdateInterval + 1;
	auto manager2 = Manager(
		catalog,
		cacheDir,
		{ manifestUrl },
		std::make_unique<FakeTransport>(),
		[&] { return clock; });
	check(
		u"new manager loads cached remote pack"_q,
		OverlayValue(manager2.overlayFor(u"ru"_q, u"ru"_q), "ayu_GhostModeEnabled")
			== u"Обновлённый режим"_q);

	note(failures == 0
		? u"SCENARIO_RESULT: PASS (failures: 0)"_q
		: u"SCENARIO_RESULT: FAIL (failures: %1, checks: %2)"_q
			.arg(failures)
			.arg(checks));
	note(u"TEST_COMPLETE"_q);

	if (logOpened) {
		logFile.close();
	}
	std::exit(failures == 0 ? 0 : 1);
}

} // namespace

void RunAyuTranslationsSelfTestIfRequested() {
	if (qEnvironmentVariable("TDESKTOP_TEST_AYU_TRANSLATIONS") != u"1"_q) {
		return;
	}
	RunSelfTest();
}

} // namespace Test
