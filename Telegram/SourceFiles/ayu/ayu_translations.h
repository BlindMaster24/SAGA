// This is the source code of SleepyGram for Desktop.
//
// We do not and cannot prevent the use of our code,
// but be respectful and credit the original author.
//
// Copyright @SleepyGram, 2026
#pragma once

#include "lang/lang_instance.h"

#include "base/basic_types.h"

#include <QtCore/QByteArray>
#include <QtCore/QHash>
#include <QtCore/QString>
#include <QtCore/QStringList>
#include <QtCore/QUrl>

#include <map>
#include <memory>
#include <optional>
#include <vector>

namespace Ayu {
namespace Translations {

inline constexpr auto kManifestSchema = 1;
inline constexpr auto kMaxManifestSize = 64 * 1024;
inline constexpr auto kMaxPackSize = 256 * 1024;
inline constexpr auto kMaxPackValueSize = 8192;
inline constexpr auto kDefaultUpdateInterval = qint64(12) * 60 * 60 * 1000;

struct Locale {
	QStringList aliases;
	QStringList plural;
};

struct Catalog {
	QHash<QString, Locale> locales;
	QHash<QString, QString> aliases;
};

struct ManifestLocale {
	QByteArray sha256;
	int size = 0;
};

struct Manifest {
	qint64 revision = 0;
	QString source;
	QString generatedAt;
	QHash<QString, ManifestLocale> locales;
};

struct RemoteState {
	Manifest manifest;
	QByteArray etag;
	qint64 lastCheck = 0;
};

struct FetchResult {
	int status = 0;
	QByteArray body;
	QByteArray etag;
	QString error;
};

using FetchCallback = Fn<void(FetchResult)>;

class FetchTransport {
public:
	virtual ~FetchTransport() = default;

	virtual void get(
		const QUrl &url,
		const QByteArray &ifNoneMatch,
		int maxBytes,
		FetchCallback done) = 0;
};

[[nodiscard]] Catalog LoadBundledCatalog(QString *error = nullptr);
[[nodiscard]] std::optional<QByteArray> LoadBundledPack(
	const QString &locale,
	QString *error = nullptr);
[[nodiscard]] QString ResolveLocale(
	const Catalog &catalog,
	const QString &id,
	const QString &baseId);
[[nodiscard]] std::optional<Manifest> ParseManifest(
	const QByteArray &json,
	QString *error = nullptr);
[[nodiscard]] std::optional<RemoteState> ParseState(
	const QByteArray &json,
	QString *error = nullptr);
[[nodiscard]] QByteArray SerializeState(const RemoteState &state);
[[nodiscard]] std::optional<Lang::Instance::Overlay> ParsePack(
	const QByteArray &json,
	bool strict,
	QString *error = nullptr,
	int *knownKeys = nullptr);
[[nodiscard]] std::vector<QUrl> DefaultManifestUrls();

class Manager {
public:
	Manager(
		Catalog catalog,
		QString cacheDirectory,
		std::vector<QUrl> manifestUrls,
		std::unique_ptr<FetchTransport> transport,
		Fn<qint64()> clock = nullptr,
		Fn<void()> overlayChanged = nullptr);
	~Manager();

	Manager(const Manager &) = delete;
	Manager &operator=(const Manager &) = delete;

	void attachLanguage();
	void start();
	void stop();
	void checkNow();
	void onLanguageChanged();
	void setUpdateInterval(qint64 interval);

	[[nodiscard]] Lang::Instance::Overlay overlayFor(
		const QString &id,
		const QString &baseId);
	[[nodiscard]] QByteArray lastError() const;
	[[nodiscard]] const RemoteState &state() const;
	[[nodiscard]] const Catalog &catalog() const;
	[[nodiscard]] bool isChecking() const;
	[[nodiscard]] QString cacheDirectory() const;

private:
	struct Impl;
	std::unique_ptr<Impl> _impl;
};

void Install();
void StartUpdates();
void CheckForUpdates();

} // namespace Translations
} // namespace Ayu
