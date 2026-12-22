// This is the source code of SleepyGram for Desktop.
//
// We do not and cannot prevent the use of our code,
// but be respectful and credit the original author.
//
// Copyright @SleepyGram, 2026
#include "ayu/ayu_translations.h"

#include "base/basic_types.h"
#include "core/launcher.h"
#include "core/version.h"
#include "lang/lang_instance.h"
#include "lang/lang_tag.h"
#include "lang_auto_counts.h"
#include "test/test_ayu_translations.h"

#include "rpl/lifetime.h"
#include "rpl/producer.h"

#include <QtCore/QCryptographicHash>
#include <QtCore/QDateTime>
#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QJsonParseError>
#include <QtCore/QJsonValue>
#include <QtCore/QPointer>
#include <QtCore/QSaveFile>
#include <QtCore/QTimer>
#include <QtNetwork/QNetworkAccessManager>
#include <QtNetwork/QNetworkReply>
#include <QtNetwork/QNetworkRequest>

#include <algorithm>
#include <cmath>
#include <limits>

namespace Ayu {
namespace Translations {
namespace {

constexpr auto kMaxStateSize = 2 * kMaxManifestSize;
constexpr auto kMaxLocaleLength = 32;
constexpr auto kMaxKeyLength = 160;
constexpr auto kMaxLocales = 64;
constexpr auto kMaxPackEntries = 2048;
constexpr auto kManifestTimeout = 15000;
constexpr auto kPackTimeout = 25000;
constexpr auto kRetryBase = qint64(15) * 60 * 1000;
constexpr auto kUnlimitedTimer = std::numeric_limits<int>::max();

const auto kIndexResource = u":/gui/langs/ayu/index.json"_q;
const auto kPackResourcePrefix = u":/gui/langs/ayu/"_q;
const auto kStateFileName = u"state.json"_q;
const auto kPacksDirectoryName = u"packs"_q;
const auto kAyuPrefix = "ayu_"_cs;
const auto kSleepyPrefix = "lng_sleepy_"_cs;

[[nodiscard]] QString CanonicalLocale(QString value) {
	return value.trimmed().toLower();
}

[[nodiscard]] bool IsCanonicalLocale(const QString &value) {
	if (value.isEmpty() || value.size() > kMaxLocaleLength) {
		return false;
	}
	for (const auto ch : value) {
		const auto code = ch.unicode();
		if (!((code >= 'a' && code <= 'z')
				|| (code >= '0' && code <= '9')
				|| code == '-')) {
			return false;
		}
	}
	return value.front() != '-' && value.back() != '-';
}

[[nodiscard]] bool IsHexSha256(const QByteArray &value) {
	if (value.size() != 64) {
		return false;
	}
	for (const auto ch : value) {
		if (!((ch >= '0' && ch <= '9')
				|| (ch >= 'a' && ch <= 'f')
				|| (ch >= 'A' && ch <= 'F'))) {
			return false;
		}
	}
	return true;
}

[[nodiscard]] bool ReadJsonInteger(
		const QJsonValue &value,
		qint64 minimum,
		qint64 maximum,
		qint64 *result) {
	if (!value.isDouble()) {
		return false;
	}
	const auto number = value.toDouble();
	if (!std::isfinite(number)
		|| number < double(minimum)
		|| number > double(maximum)
		|| std::floor(number) != number) {
		return false;
	}
	*result = static_cast<qint64>(number);
	return true;
}

[[nodiscard]] bool ReadBoundedString(
		const QJsonValue &value,
		int maximumLength,
		QString *result) {
	if (!value.isString()) {
		return false;
	}
	const auto text = value.toString();
	if (text.size() > maximumLength) {
		return false;
	}
	*result = text;
	return true;
}

[[nodiscard]] bool IsCanonicalKey(const QByteArray &key) {
	if (key.size() > kMaxKeyLength
		|| (!key.startsWith(kAyuPrefix)
			&& !key.startsWith(kSleepyPrefix))) {
		return false;
	}
	for (const auto ch : key) {
		const auto code = static_cast<uchar>(ch);
		if (!((code >= 'a' && code <= 'z')
				|| (code >= 'A' && code <= 'Z')
				|| (code >= '0' && code <= '9')
				|| code == '_'
				|| code == '#')) {
			return false;
		}
	}
	return true;
}

[[nodiscard]] bool HasControlCharacters(const QString &text) {
	for (const auto ch : text) {
		const auto code = ch.unicode();
		if (code == 0 || code == 0x7F
			|| (code < 0x20 && code != '\n' && code != '\r' && code != '\t')) {
			return true;
		}
	}
	return false;
}

[[nodiscard]] std::vector<int> ExtractOriginalTags(const QString &text) {
	auto result = std::vector<int>();
	for (auto i = 0; i + 3 < text.size(); ++i) {
		if (text[i].unicode() == Lang::kTextCommand
			&& text[i + 1].unicode() == Lang::kTextCommandLangTag
			&& text[i + 3].unicode() == Lang::kTextCommand) {
			result.push_back(int(text[i + 2].unicode()) - 0x20);
			i += 3;
		}
	}
	std::sort(result.begin(), result.end());
	return result;
}

[[nodiscard]] std::vector<int> ExtractTranslationTags(const QString &text) {
	auto result = std::vector<int>();
	for (auto i = 0; i != text.size(); ++i) {
		if (text[i] != '{') {
			continue;
		}
		auto j = i + 1;
		for (; j != text.size(); ++j) {
			const auto code = text[j].unicode();
			if (code == '}') {
				break;
			}
			if (!((code >= 'a' && code <= 'z')
					|| (code >= 'A' && code <= 'Z')
					|| (code >= '0' && code <= '9')
					|| code == '_')) {
				break;
			}
		}
		if (j != text.size() && text[j] == '}' && j > i + 1) {
			const auto name = text.mid(i + 1, j - i - 1).toLatin1();
			result.push_back(int(Lang::GetTagIndex(
				QLatin1String(name))));
			i = j;
		}
	}
	std::sort(result.begin(), result.end());
	return result;
}

[[nodiscard]] QStringList ExtractPercentPlaceholders(const QString &text) {
	auto result = QStringList();
	for (auto i = 0; i != text.size(); ++i) {
		if (text[i] != '%') {
			continue;
		}
		auto j = i + 1;
		for (; j != text.size()
			&& text[j].unicode() >= '0'
			&& text[j].unicode() <= '9'; ++j) {
		}
		if (j > i + 1 && j - i <= 4) {
			result.push_back(text.mid(i, j - i));
			i = j - 1;
		}
	}
	result.sort();
	return result;
}

[[nodiscard]] QString OriginalTemplate(const QByteArray &key) {
	const auto direct = Lang::GetKeyIndex(QLatin1String(key));
	if (direct != Lang::kKeysCount) {
		const auto value = Lang::GetOriginalValue(direct);
		if (!value.isEmpty()) {
			return value;
		}
	}
	const auto hash = key.indexOf('#');
	if (hash > 0) {
		const auto base = key.left(hash);
		const auto index = Lang::GetKeyIndex(QLatin1String(base));
		if (index != Lang::kKeysCount) {
			return Lang::GetOriginalValue(index);
		}
	}
	return QString();
}

[[nodiscard]] bool ReadManifestObject(
		const QJsonObject &object,
		Manifest *result,
		QString *error) {
	const auto fail = [&](const QString &text) {
		if (error) {
			*error = text;
		}
		return false;
	};
	auto schema = qint64(0);
	if (!ReadJsonInteger(object.value(u"schema"_q), 0, 1000, &schema)) {
		return fail(u"Manifest schema is missing"_q);
	}
	if (schema != kManifestSchema) {
		return fail(u"Unsupported manifest schema %1"_q.arg(schema));
	}
	Manifest manifest;
	if (!ReadJsonInteger(
			object.value(u"revision"_q),
			1,
			qint64(9007199254740991LL),
			&manifest.revision)) {
		return fail(u"Manifest revision is invalid"_q);
	}
	for (const auto name : { "source", "generatedAt" }) {
		const auto value = object.value(QLatin1String(name));
		if (!value.isUndefined()) {
			auto text = QString();
			if (!ReadBoundedString(value, 256, &text)) {
				return fail(u"Manifest %1 is invalid"_q.arg(QLatin1String(name)));
			}
			if (QLatin1String(name) == QLatin1String("source")) {
				manifest.source = text;
			} else {
				manifest.generatedAt = text;
			}
		}
	}
	const auto localesValue = object.value(u"locales"_q);
	if (!localesValue.isObject()) {
		return fail(u"Manifest locales are missing"_q);
	}
	const auto localesObject = localesValue.toObject();
	if (localesObject.size() <= 0 || localesObject.size() > kMaxLocales) {
		return fail(u"Manifest locale count is invalid"_q);
	}
	for (auto i = localesObject.begin(); i != localesObject.end(); ++i) {
		const auto locale = CanonicalLocale(i.key());
		if (!IsCanonicalLocale(locale) || i.key() != locale) {
			return fail(u"Invalid locale id in manifest"_q);
		}
		if (!i.value().isObject()) {
			return fail(u"Invalid locale entry for %1"_q.arg(locale));
		}
		const auto entry = i.value().toObject();
		const auto sha = entry.value(u"sha256"_q).toString().toLatin1().toLower();
		if (!IsHexSha256(sha)) {
			return fail(u"Invalid SHA-256 for %1"_q.arg(locale));
		}
		auto size = qint64(0);
		if (!ReadJsonInteger(entry.value(u"size"_q), 1, kMaxPackSize, &size)) {
			return fail(u"Invalid size for %1"_q.arg(locale));
		}
		manifest.locales.insert(locale, ManifestLocale{
			.sha256 = sha,
			.size = int(size),
		});
	}
	*result = std::move(manifest);
	if (error) {
		error->clear();
	}
	return true;
}

[[nodiscard]] std::optional<QJsonObject> ParseJsonObject(
		const QByteArray &json,
		int maxBytes,
		QString *error) {
	if (json.size() > maxBytes) {
		if (error) {
			*error = u"JSON is too large"_q;
		}
		return std::nullopt;
	}
	auto parseError = QJsonParseError();
	const auto document = QJsonDocument::fromJson(json, &parseError);
	if (parseError.error != QJsonParseError::NoError
		|| !document.isObject()) {
		if (error) {
			*error = parseError.error != QJsonParseError::NoError
				? parseError.errorString()
				: u"Expected a JSON object"_q;
		}
		return std::nullopt;
	}
	return document.object();
}

[[nodiscard]] QString NormalizeSha(QByteArray value) {
	return QString::fromLatin1(value.toLower());
}

[[nodiscard]] QByteArray Sha256Hex(const QByteArray &data) {
	return QCryptographicHash::hash(
		data,
		QCryptographicHash::Sha256).toHex();
}

[[nodiscard]] QString StatePath(const QString &cacheDirectory) {
	return QDir(cacheDirectory).filePath(kStateFileName);
}

[[nodiscard]] QString PackPath(
		const QString &cacheDirectory,
		const QByteArray &sha256) {
	return QDir(cacheDirectory).filePath(
		kPacksDirectoryName
		+ u"/"_q
		+ NormalizeSha(sha256)
		+ u".json"_q);
}

[[nodiscard]] bool WriteFileAtomic(
		const QString &path,
		const QByteArray &content) {
	const auto parent = QFileInfo(path).absolutePath();
	if (!QDir().mkpath(parent)) {
		return false;
	}
	auto file = QSaveFile(path);
	if (!file.open(QIODevice::WriteOnly)) {
		return false;
	}
	if (file.write(content) != content.size()) {
		file.cancelWriting();
		return false;
	}
	return file.commit();
}

class QtFetchTransport final : public QObject, public FetchTransport {
public:
	QtFetchTransport()
	: _network(this) {
	}

	void get(
			const QUrl &url,
			const QByteArray &ifNoneMatch,
			int maxBytes,
			FetchCallback done) override {
		auto request = QNetworkRequest(url);
		request.setHeader(
			QNetworkRequest::UserAgentHeader,
			u"SleepyGram/"_q + QString::fromLatin1(AppVersionStr));
		request.setTransferTimeout(
			url.path().endsWith(u"manifest.json"_q)
				? kManifestTimeout
				: kPackTimeout);
		request.setAttribute(
			QNetworkRequest::RedirectPolicyAttribute,
			QNetworkRequest::NoLessSafeRedirectPolicy);
		if (!ifNoneMatch.isEmpty()) {
			request.setRawHeader("If-None-Match", ifNoneMatch);
		}
		const auto reply = _network.get(request);
		connect(
			reply,
			&QNetworkReply::downloadProgress,
			this,
			[reply, maxBytes](qint64 received, qint64 total) {
				if (received > maxBytes || total > maxBytes) {
					reply->abort();
				}
			});
		connect(
			reply,
			&QNetworkReply::finished,
			this,
			[reply, maxBytes, done = std::move(done)]() mutable {
				auto result = FetchResult();
				result.status = reply
					->attribute(QNetworkRequest::HttpStatusCodeAttribute)
					.toInt();
				result.etag = reply->rawHeader("ETag");
				result.error = reply->errorString();
				const auto data = reply->readAll();
				if (data.size() > maxBytes) {
					result.status = 0;
					result.body.clear();
					result.error = u"Response is too large"_q;
				} else if (result.status == 200
					|| result.status == 304) {
					result.body = data;
					if (reply->error() != QNetworkReply::NoError
						&& result.status != 304) {
						result.status = 0;
					}
				} else if (reply->error() != QNetworkReply::NoError) {
					result.status = 0;
				}
				reply->deleteLater();
				done(std::move(result));
			});
	}

private:
	QNetworkAccessManager _network;
};

} // namespace

Catalog LoadBundledCatalog(QString *error) {
	auto result = Catalog();
	const auto fail = [&](const QString &text) {
		if (error) {
			*error = text;
		}
		LOG(("Ayu translations: %1").arg(text));
		return Catalog();
	};
	auto file = QFile(kIndexResource);
	if (!file.open(QIODevice::ReadOnly)) {
		return fail(u"Could not open bundled locale index"_q);
	}
	const auto content = file.read(kMaxManifestSize + 1);
	if (content.size() > kMaxManifestSize) {
		return fail(u"Bundled locale index is too large"_q);
	}
	QString parseError;
	const auto object = ParseJsonObject(content, kMaxManifestSize, &parseError);
	if (!object) {
		return fail(u"Bundled locale index is invalid: %1"_q.arg(parseError));
	}
	auto schema = qint64(0);
	if (!ReadJsonInteger(object->value("schema"), 0, 1000, &schema)
		|| schema != kManifestSchema) {
		return fail(u"Unsupported bundled locale index schema"_q);
	}
	const auto localesValue = object->value("locales");
	if (!localesValue.isObject()) {
		return fail(u"Bundled locale index has no locales"_q);
	}
	const auto locales = localesValue.toObject();
	for (auto i = locales.begin(); i != locales.end(); ++i) {
		const auto canonical = CanonicalLocale(i.key());
		if (!IsCanonicalLocale(canonical)
			|| i.key() != canonical
			|| !i.value().isObject()) {
			return fail(u"Invalid bundled locale entry"_q);
		}
		const auto entry = i.value().toObject();
		auto info = Locale();
		const auto aliasesValue = entry.value(u"aliases"_q);
		if (!aliasesValue.isUndefined()) {
			if (!aliasesValue.isArray()) {
				return fail(u"Invalid aliases for %1"_q.arg(canonical));
			}
			for (const auto aliasValue : aliasesValue.toArray()) {
				auto alias = QString();
				if (!ReadBoundedString(aliasValue, kMaxLocaleLength, &alias)) {
					return fail(u"Invalid alias for %1"_q.arg(canonical));
				}
				alias = CanonicalLocale(alias);
				if (!IsCanonicalLocale(alias)) {
					return fail(u"Invalid alias for %1"_q.arg(canonical));
				}
				if (result.aliases.contains(alias)
					&& result.aliases.value(alias) != canonical) {
					return fail(u"Duplicate alias %1"_q.arg(alias));
				}
				info.aliases.push_back(alias);
			}
		}
		const auto pluralValue = entry.value(u"plural"_q);
		if (!pluralValue.isUndefined()) {
			if (!pluralValue.isArray()) {
				return fail(u"Invalid plural forms for %1"_q.arg(canonical));
			}
			for (const auto pluralValueItem : pluralValue.toArray()) {
				auto form = QString();
				if (!ReadBoundedString(pluralValueItem, 16, &form)) {
					return fail(u"Invalid plural form for %1"_q.arg(canonical));
				}
				if (form != u"zero"_q
					&& form != u"one"_q
					&& form != u"two"_q
					&& form != u"few"_q
					&& form != u"many"_q
					&& form != u"other"_q) {
					return fail(u"Unknown plural form for %1"_q.arg(canonical));
				}
				info.plural.push_back(form);
			}
		}
		result.locales.insert(canonical, info);
	}
	for (auto i = result.locales.begin(); i != result.locales.end(); ++i) {
		for (const auto &alias : i.value().aliases) {
			if (!result.locales.contains(alias)) {
				result.aliases.insert(alias, i.key());
			}
		}
	}
	if (error) {
		error->clear();
	}
	return result;
}

std::optional<QByteArray> LoadBundledPack(
		const QString &locale,
		QString *error) {
	if (!IsCanonicalLocale(locale)) {
		if (error) {
			*error = u"Invalid locale id"_q;
		}
		return std::nullopt;
	}
	auto file = QFile(kPackResourcePrefix + locale + u".json"_q);
	if (!file.open(QIODevice::ReadOnly)) {
		if (error) {
			*error = u"Bundled pack is missing for %1"_q.arg(locale);
		}
		return std::nullopt;
	}
	const auto content = file.read(kMaxPackSize + 1);
	if (content.size() > kMaxPackSize) {
		if (error) {
			*error = u"Bundled pack is too large"_q;
		}
		return std::nullopt;
	}
	if (error) {
		error->clear();
	}
	return content;
}

QString ResolveLocale(
		const Catalog &catalog,
		const QString &id,
		const QString &baseId) {
	const auto find = [&](QString value) {
		value = CanonicalLocale(std::move(value));
		if (value.isEmpty() || value.startsWith('#')) {
			return QString();
		}
		if (catalog.locales.contains(value)) {
			return value;
		}
		return catalog.aliases.value(value);
	};
	if (const auto byId = find(id); !byId.isEmpty()) {
		return byId;
	}
	return find(baseId);
}

std::optional<Manifest> ParseManifest(
		const QByteArray &json,
		QString *error) {
	QString parseError;
	const auto object = ParseJsonObject(json, kMaxManifestSize, &parseError);
	if (!object) {
		if (error) {
			*error = parseError;
		}
		return std::nullopt;
	}
	auto result = Manifest();
	if (!ReadManifestObject(*object, &result, error)) {
		return std::nullopt;
	}
	return result;
}

std::optional<RemoteState> ParseState(
		const QByteArray &json,
		QString *error) {
	QString parseError;
	const auto object = ParseJsonObject(json, kMaxStateSize, &parseError);
	if (!object) {
		if (error) {
			*error = parseError;
		}
		return std::nullopt;
	}
	auto state = RemoteState();
	if (!ReadManifestObject(*object, &state.manifest, error)) {
		return std::nullopt;
	}
	const auto etagValue = object->value("etag");
	if (!etagValue.isUndefined()) {
		auto etag = QString();
		if (!ReadBoundedString(etagValue, 256, &etag)) {
			if (error) {
				*error = u"Invalid ETag in state"_q;
			}
			return std::nullopt;
		}
		state.etag = etag.toLatin1();
	}
	const auto lastCheckValue = object->value("lastCheck");
	if (!lastCheckValue.isUndefined()
		&& !ReadJsonInteger(
			lastCheckValue,
			0,
			qint64(9007199254740991LL),
			&state.lastCheck)) {
		if (error) {
			*error = u"Invalid lastCheck in state"_q;
		}
		return std::nullopt;
	}
	if (error) {
		error->clear();
	}
	return state;
}

QByteArray SerializeState(const RemoteState &state) {
	auto object = QJsonObject();
	object.insert(u"schema"_q, kManifestSchema);
	object.insert(u"revision"_q, double(state.manifest.revision));
	if (!state.manifest.source.isEmpty()) {
		object.insert(u"source"_q, state.manifest.source);
	}
	if (!state.manifest.generatedAt.isEmpty()) {
		object.insert(u"generatedAt"_q, state.manifest.generatedAt);
	}
	auto locales = QJsonObject();
	for (auto i = state.manifest.locales.begin();
		i != state.manifest.locales.end();
		++i) {
		auto entry = QJsonObject();
		entry.insert(
			u"sha256"_q,
			QString::fromLatin1(i.value().sha256.toLower()));
		entry.insert(u"size"_q, i.value().size);
		locales.insert(i.key(), entry);
	}
	object.insert(u"locales"_q, locales);
	if (!state.etag.isEmpty()) {
		object.insert(u"etag"_q, QString::fromLatin1(state.etag));
	}
	object.insert(u"lastCheck"_q, double(state.lastCheck));
	return QJsonDocument(object).toJson(QJsonDocument::Compact);
}

std::optional<Lang::Instance::Overlay> ParsePack(
		const QByteArray &json,
		bool strict,
		QString *error,
		int *knownKeys) {
	const auto fail = [&](const QString &text) {
		if (error) {
			*error = text;
		}
		if (knownKeys) {
			*knownKeys = 0;
		}
		return std::optional<Lang::Instance::Overlay>();
	};
	if (json.size() > kMaxPackSize) {
		return fail(u"Pack is too large"_q);
	}
	if (json.startsWith("\xEF\xBB\xBF")) {
		return fail(u"Pack has a UTF-8 BOM"_q);
	}
	QString parseError;
	const auto object = ParseJsonObject(json, kMaxPackSize, &parseError);
	if (!object) {
		return fail(u"Invalid pack JSON: %1"_q.arg(parseError));
	}
	if (object->size() > kMaxPackEntries) {
		return fail(u"Too many keys in pack"_q);
	}
	auto result = Lang::Instance::Overlay();
	auto count = 0;
	for (auto i = object->begin(); i != object->end(); ++i) {
		const auto keyText = i.key();
		if (!keyText.startsWith(u"ayu_"_q)
			&& !keyText.startsWith(u"lng_sleepy_"_q)) {
			return fail(u"Pack key is outside SleepyGram namespace"_q);
		}
		const auto key = keyText.toLatin1();
		if (keyText.size() > kMaxKeyLength
			|| QString::fromLatin1(key) != keyText
			|| !IsCanonicalKey(key)) {
			return fail(u"Invalid pack key: %1"_q.arg(keyText));
		}
		const auto index = Lang::GetKeyIndex(QLatin1String(key));
		if (index == Lang::kKeysCount) {
			if (strict) {
				return fail(u"Unknown pack key: %1"_q.arg(keyText));
			}
			continue;
		}
		if (!i.value().isString()) {
			return fail(u"Pack value is not a string for %1"_q.arg(keyText));
		}
		const auto text = i.value().toString();
		if (text.isEmpty()
			|| text.size() > kMaxPackValueSize
			|| HasControlCharacters(text)) {
			return fail(u"Invalid pack value for %1"_q.arg(keyText));
		}
		const auto raw = text.toUtf8();
		if (raw.size() > kMaxPackSize
			|| !Lang::ValidateValue(key, raw)) {
			return fail(u"Malformed value for %1"_q.arg(keyText));
		}
		const auto templ = OriginalTemplate(key);
		if (!templ.isEmpty()) {
			const auto expectedTags = ExtractOriginalTags(templ);
			const auto actualTags = ExtractTranslationTags(text);
			const auto expectedPercents = ExtractPercentPlaceholders(templ);
			const auto actualPercents = ExtractPercentPlaceholders(text);
			if (expectedTags != actualTags
				|| expectedPercents != actualPercents) {
				return fail(u"Placeholders mismatch for %1"_q.arg(keyText));
			}
		}
		result[key] = raw;
		++count;
	}
	if (count == 0) {
		return fail(u"Pack has no known SleepyGram keys"_q);
	}
	if (knownKeys) {
		*knownKeys = count;
	}
	if (error) {
		error->clear();
	}
	return result;
}

std::vector<QUrl> DefaultManifestUrls() {
	return {
		QUrl(u"https://raw.githubusercontent.com/slpkbt/SleepyGram/l10n/ayu/manifest.json"_q),
		QUrl(u"https://cdn.jsdelivr.net/gh/slpkbt/SleepyGram@l10n/ayu/manifest.json"_q),
	};
}

struct Manager::Impl final : QObject {
	Impl(
		Catalog catalog,
		QString cacheDirectory,
		std::vector<QUrl> manifestUrls,
		std::unique_ptr<FetchTransport> transport,
		Fn<qint64()> clock,
		Fn<void()> overlayChanged);

	[[nodiscard]] qint64 now() const {
		return _clock ? _clock() : QDateTime::currentMSecsSinceEpoch();
	}

	[[nodiscard]] QString activeLocale() const {
		const auto &lang = Lang::GetInstance();
		return ResolveLocale(_catalog, lang.id(), lang.baseId());
	}

	[[nodiscard]] const Lang::Instance::Overlay *bundled(
		const QString &canonical) {
		auto i = _bundledCache.find(canonical);
		if (i != _bundledCache.end()) {
			return i->second ? &*i->second : nullptr;
		}
		auto parsed = std::optional<Lang::Instance::Overlay>();
		if (_catalog.locales.contains(canonical)) {
			QString error;
			const auto raw = LoadBundledPack(canonical, &error);
			if (raw) {
				if (auto pack = ParsePack(*raw, true, &error)) {
					parsed = std::move(pack);
				} else {
					LOG(("Ayu translations: bundled %1 pack rejected: %2"
						).arg(canonical).arg(error));
				}
			} else {
				LOG(("Ayu translations: %1").arg(error));
			}
		}
		i = _bundledCache.emplace(canonical, std::move(parsed)).first;
		return i->second ? &*i->second : nullptr;
	}

	[[nodiscard]] const Lang::Instance::Overlay *remote(
		const QByteArray &sha256,
		int size,
		bool retryMissing) {
		const auto normalized = sha256.toLower();
		auto i = _packCache.find(normalized);
		if (i != _packCache.end()) {
			const auto sizeIt = _packSizes.find(normalized);
			return (i->second
				&& sizeIt != _packSizes.end()
				&& sizeIt->second == size)
				? &*i->second
				: nullptr;
		}
		auto parsed = std::optional<Lang::Instance::Overlay>();
		auto file = QFile(PackPath(_cacheDirectory, normalized));
		if (file.exists()
			&& file.open(QIODevice::ReadOnly)
			&& file.size() == size
			&& file.size() <= kMaxPackSize) {
			const auto data = file.readAll();
			if (data.size() == size
				&& Sha256Hex(data) == normalized) {
				QString error;
				if (auto pack = ParsePack(data, false, &error)) {
					parsed = std::move(pack);
					_packSizes[normalized] = size;
					LOG(("Ayu translations: loaded cached %1 pack %2")
						.arg(QString::fromLatin1(normalized.left(12)),
							QString::number(size)));
				} else {
					LOG(("Ayu translations: cached pack rejected: %1")
						.arg(error));
				}
			}
		}
		if (!parsed && !retryMissing) {
			return nullptr;
		}
		i = _packCache.emplace(normalized, std::move(parsed)).first;
		return i->second ? &*i->second : nullptr;
	}

	void loadState() {
		auto file = QFile(StatePath(_cacheDirectory));
		if (!file.exists() || !file.open(QIODevice::ReadOnly)) {
			return;
		}
		if (file.size() > kMaxStateSize) {
			LOG(("Ayu translations: state file is too large"));
			return;
		}
		QString error;
		if (auto parsed = ParseState(file.readAll(), &error)) {
			_state = std::move(*parsed);
			LOG(("Ayu translations: state revision %1 loaded")
				.arg(_state.manifest.revision));
		} else {
			LOG(("Ayu translations: invalid state ignored: %1").arg(error));
		}
	}

	void saveState() {
		if (_cacheDirectory.isEmpty()) {
			return;
		}
		if (!WriteFileAtomic(
				StatePath(_cacheDirectory),
				SerializeState(_state))) {
			LOG(("Ayu translations: could not write state file"));
		}
	}

	void savePackCache(
			const QByteArray &sha256,
			const QByteArray &content) {
		if (_cacheDirectory.isEmpty()) {
			return;
		}
		if (!WriteFileAtomic(
				PackPath(_cacheDirectory, sha256),
				content)) {
			LOG(("Ayu translations: could not cache pack"));
		}
	}

	bool activePackMissing() {
		const auto canonical = activeLocale();
		if (canonical.isEmpty()
			|| !_state.manifest.locales.contains(canonical)) {
			return false;
		}
		const auto &entry = _state.manifest.locales[canonical];
		return remote(entry.sha256, entry.size, false) == nullptr;
	}

	void attach() {
		if (_attached) {
			return;
		}
		_attached = true;
		Lang::GetInstance().idChanges()
			| rpl::on_next([this](const QString &) {
				languageChanged();
			}, _languageLifetime);
	}

	void start() {
		_updatesStarted = true;
		_timer.setSingleShot(true);
		if (_timer.isActive()) {
			return;
		}
		if (needsCheck()) {
			checkNow();
		} else {
			scheduleNext();
		}
	}

	void stop() {
		_updatesStarted = false;
		_timer.stop();
	}

	bool needsCheck() {
		if (_manifestUrls.empty() || !_transport) {
			return false;
		}
		if (_state.manifest.revision == 0
			|| _state.lastCheck == 0
			|| now() - _state.lastCheck >= _interval) {
			return true;
		}
		const auto canonical = activeLocale();
		if (canonical.isEmpty()
			|| !_state.manifest.locales.contains(canonical)) {
			return false;
		}
		const auto &entry = _state.manifest.locales[canonical];
		return remote(entry.sha256, entry.size, false) == nullptr;
	}

	void languageChanged() {
		if (!_updatesStarted || _busy) {
			return;
		}
		if (needsCheck()) {
			checkNow();
		} else {
			scheduleNext();
		}
	}

	void checkNow() {
		if (_busy || _manifestUrls.empty() || !_transport) {
			return;
		}
		_busy = true;
		_lastError.clear();
		requestManifest(0);
	}

	void requestManifest(int endpointIndex) {
		if (endpointIndex >= int(_manifestUrls.size()) || !_transport) {
			finishFailure(_lastError.isEmpty()
				? u"Could not load manifest"_q
				: _lastError);
			return;
		}
		const auto url = _manifestUrls[endpointIndex];
		const auto guard = QPointer<Impl>(this);
		_transport->get(
			url,
			_state.etag,
			kMaxManifestSize,
			[guard, endpointIndex](FetchResult result) {
				if (guard) {
					guard->_manifestResponse(
						endpointIndex,
						std::move(result));
				}
			});
	}

	void _manifestResponse(int endpointIndex, FetchResult result) {
		const auto tryNext = [&](const QString &reason) {
			_lastError = reason.toUtf8();
			if (endpointIndex + 1 < int(_manifestUrls.size())) {
				requestManifest(endpointIndex + 1);
			} else {
				finishFailure(reason);
			}
		};
		if (result.status == 304) {
			_state.lastCheck = now();
			if (!result.etag.isEmpty()) {
				_state.etag = result.etag;
			}
			saveState();
			ensureCurrentPack();
			return;
		}
		if (result.status != 200) {
			tryNext(result.error.isEmpty()
				? u"Manifest request failed"_q
				: result.error);
			return;
		}
		QString parseError;
		auto manifest = ParseManifest(result.body, &parseError);
		if (!manifest) {
			tryNext(u"Manifest parse error: "_q + parseError);
			return;
		}
		if (manifest->revision < _state.manifest.revision) {
			if (endpointIndex + 1 < int(_manifestUrls.size())) {
				requestManifest(endpointIndex + 1);
				return;
			}
			_lastError.clear();
			_state.lastCheck = now();
			saveState();
			finishSuccess(false);
			return;
		}
		if (manifest->revision == _state.manifest.revision) {
			_state.etag = result.etag;
			_state.lastCheck = now();
			saveState();
			ensureCurrentPack();
			return;
		}
		_pendingManifest = std::move(*manifest);
		_pendingEtag = result.etag;
		const auto canonical = activeLocale();
		if (!canonical.isEmpty()
			&& _pendingManifest.locales.contains(canonical)) {
			const auto entry = _pendingManifest.locales[canonical];
			if (remote(entry.sha256, entry.size, false)) {
				commitPending();
			} else {
				requestPack(
					canonical,
					entry,
					0,
					true);
			}
		} else {
			commitPending();
		}
	}

	void commitPending() {
		_state.manifest = std::move(_pendingManifest);
		_state.etag = std::move(_pendingEtag);
		_state.lastCheck = now();
		saveState();
		finishSuccess(true);
	}

	void ensureCurrentPack() {
		const auto canonical = activeLocale();
		if (canonical.isEmpty()
			|| !_state.manifest.locales.contains(canonical)) {
			finishSuccess(false);
			return;
		}
		const auto entry = _state.manifest.locales[canonical];
		if (remote(entry.sha256, entry.size, false)) {
			finishSuccess(false);
			return;
		}
		requestPack(canonical, entry, 0, false);
	}

	void requestPack(
			const QString &canonical,
			const ManifestLocale &entry,
			int endpointIndex,
			bool commit) {
		if (endpointIndex >= int(_manifestUrls.size()) || !_transport) {
			finishFailure(_lastError.isEmpty()
				? u"Could not load translation pack"_q
				: _lastError);
			return;
		}
		const auto url = _manifestUrls[endpointIndex].resolved(
			QUrl(u"packs/"_q
				+ NormalizeSha(entry.sha256)
				+ u".json"_q));
		const auto guard = QPointer<Impl>(this);
		_transport->get(
			url,
			QByteArray(),
			kMaxPackSize,
			[guard, canonical, entry, endpointIndex, commit](
					FetchResult result) {
				if (guard) {
					guard->_packResponse(
						canonical,
						entry,
						endpointIndex,
						commit,
						std::move(result));
				}
			});
	}

	void _packResponse(
			const QString &canonical,
			const ManifestLocale &entry,
			int endpointIndex,
			bool commit,
			FetchResult result) {
		const auto tryNext = [&](const QString &reason) {
			_lastError = reason.toUtf8();
			if (endpointIndex + 1 < int(_manifestUrls.size())) {
				requestPack(canonical, entry, endpointIndex + 1, commit);
			} else {
				finishFailure(reason);
			}
		};
		if (result.status != 200) {
			tryNext(result.error.isEmpty()
				? u"Pack request failed"_q
				: result.error);
			return;
		}
		if (result.body.size() != entry.size
			|| result.body.size() > kMaxPackSize) {
			tryNext(u"Pack size mismatch for %1"_q.arg(canonical));
			return;
		}
		if (Sha256Hex(result.body) != entry.sha256.toLower()) {
			tryNext(u"Pack SHA-256 mismatch for %1"_q.arg(canonical));
			return;
		}
		QString parseError;
		auto parsed = ParsePack(result.body, false, &parseError);
		if (!parsed) {
			tryNext(u"Pack validation failed for %1: %2"_q
				.arg(canonical).arg(parseError));
			return;
		}
		savePackCache(entry.sha256, result.body);
		_packCache[entry.sha256.toLower()] = std::move(*parsed);
		_packSizes[entry.sha256.toLower()] = entry.size;
		if (commit) {
			commitPending();
		} else {
			_state.lastCheck = now();
			saveState();
			finishSuccess(true);
		}
	}

	void finishSuccess(bool notify) {
		_busy = false;
		_failures = 0;
		_lastError.clear();
		_pendingManifest = Manifest();
		_pendingEtag.clear();
		if (notify && _overlayChanged) {
			_overlayChanged();
		}
		scheduleNext();
	}

	void finishFailure(const QString &error) {
		_busy = false;
		++_failures;
		_lastError = error.toUtf8();
		_pendingManifest = Manifest();
		_pendingEtag.clear();
		LOG(("Ayu translations: update failed: %1").arg(error));
		scheduleBackoff();
	}

	void scheduleNext() {
		if (!_updatesStarted) {
			return;
		}
		const auto due = _state.lastCheck + _interval;
		const auto delay = std::max<qint64>(0, due - now());
		_timer.start(int(std::min<qint64>(delay, kUnlimitedTimer)));
	}

	void scheduleBackoff() {
		if (!_updatesStarted) {
			return;
		}
		auto delay = kRetryBase;
		for (auto i = 1; i < _failures && delay < _interval; ++i) {
			delay = std::min(_interval, delay * 2);
		}
		_timer.start(int(std::min<qint64>(delay, kUnlimitedTimer)));
	}

	Lang::Instance::Overlay overlayFor(
			const QString &id,
			const QString &baseId) {
		const auto canonical = ResolveLocale(_catalog, id, baseId);
		if (canonical.isEmpty()) {
			return {};
		}
		auto result = Lang::Instance::Overlay();
		if (const auto data = bundled(canonical)) {
			result = *data;
		}
		if (_state.manifest.locales.contains(canonical)) {
			const auto &entry = _state.manifest.locales[canonical];
			if (const auto data = remote(entry.sha256, entry.size, true)) {
				for (const auto &[key, value] : *data) {
					result[key] = value;
				}
			}
		}
		return result;
	}

	Catalog _catalog;
	QString _cacheDirectory;
	std::vector<QUrl> _manifestUrls;
	std::unique_ptr<FetchTransport> _transport;
	Fn<qint64()> _clock;
	Fn<void()> _overlayChanged;
	RemoteState _state;
	Manifest _pendingManifest;
	QByteArray _pendingEtag;
	QByteArray _lastError;
	qint64 _interval = kDefaultUpdateInterval;
	int _failures = 0;
	bool _attached = false;
	bool _updatesStarted = false;
	bool _busy = false;
	std::map<QString, std::optional<Lang::Instance::Overlay>> _bundledCache;
	std::map<QByteArray, std::optional<Lang::Instance::Overlay>> _packCache;
	std::map<QByteArray, int> _packSizes;
	rpl::lifetime _languageLifetime;
	QTimer _timer;
};

Manager::Impl::Impl(
	Catalog catalog,
	QString cacheDirectory,
	std::vector<QUrl> manifestUrls,
	std::unique_ptr<FetchTransport> transport,
	Fn<qint64()> clock,
	Fn<void()> overlayChanged)
: _catalog(std::move(catalog))
, _cacheDirectory(std::move(cacheDirectory))
, _manifestUrls(std::move(manifestUrls))
, _transport(std::move(transport))
, _clock(std::move(clock))
, _overlayChanged(std::move(overlayChanged)) {
	connect(&_timer, &QTimer::timeout, this, [this] {
		checkNow();
	});
	loadState();
}

Manager::Manager(
	Catalog catalog,
	QString cacheDirectory,
	std::vector<QUrl> manifestUrls,
	std::unique_ptr<FetchTransport> transport,
	Fn<qint64()> clock,
	Fn<void()> overlayChanged)
: _impl(std::make_unique<Impl>(
	std::move(catalog),
	std::move(cacheDirectory),
	std::move(manifestUrls),
	std::move(transport),
	std::move(clock),
	std::move(overlayChanged))) {
}

Manager::~Manager() = default;

void Manager::attachLanguage() {
	_impl->attach();
}

void Manager::start() {
	_impl->start();
}

void Manager::stop() {
	_impl->stop();
}

void Manager::checkNow() {
	_impl->checkNow();
}

void Manager::onLanguageChanged() {
	_impl->languageChanged();
}

void Manager::setUpdateInterval(qint64 interval) {
	_impl->_interval = std::max<qint64>(1000, interval);
}

Lang::Instance::Overlay Manager::overlayFor(
		const QString &id,
		const QString &baseId) {
	return _impl->overlayFor(id, baseId);
}

QByteArray Manager::lastError() const {
	return _impl->_lastError;
}

const RemoteState &Manager::state() const {
	return _impl->_state;
}

const Catalog &Manager::catalog() const {
	return _impl->_catalog;
}

bool Manager::isChecking() const {
	return _impl->_busy;
}

QString Manager::cacheDirectory() const {
	return _impl->_cacheDirectory;
}

namespace {

std::unique_ptr<Manager> &CurrentManager() {
	static auto result = std::unique_ptr<Manager>();
	return result;
}

} // namespace

void Install() {
	Test::RunAyuTranslationsSelfTestIfRequested();
	if (CurrentManager()) {
		return;
	}
	auto catalog = LoadBundledCatalog();
	const auto cacheDirectory = QDir(cWorkingDir()).filePath(
		u"tdata/ayu/languages"_q);
	auto manager = std::make_unique<Manager>(
		std::move(catalog),
		cacheDirectory,
		DefaultManifestUrls(),
		std::make_unique<QtFetchTransport>(),
		Fn<qint64()>(),
		[] {
			Lang::GetInstance().refreshOverlay();
		});
	manager->attachLanguage();
	auto raw = manager.get();
	Lang::GetInstance().setOverlayProvider(
		[raw](const QString &id, const QString &baseId) {
			return raw->overlayFor(id, baseId);
		});
	CurrentManager() = std::move(manager);
	Lang::GetInstance().refreshOverlay();
}

void StartUpdates() {
	if (const auto &manager = CurrentManager()) {
		manager->start();
	}
}

void CheckForUpdates() {
	if (const auto &manager = CurrentManager()) {
		manager->checkNow();
	}
}

} // namespace Translations
} // namespace Ayu
