/*
This file is part of SAGA Desktop.

For license and copyright information please follow this link:
https://github.com/BlindMaster24/SAGA/blob/dev/LEGAL
*/
#include "core/saga_data_migration.h"

#include "base/basic_types.h"
#include "core/version.h"

#include <QtCore/QDir>
#include <QtCore/QDirIterator>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QStandardPaths>

namespace Core::SagaMigration {
namespace {

QString NormalizedDirectory(const QString &path) {
	if (path.isEmpty()) {
		return {};
	}
	auto result = QDir::cleanPath(path);
	if (!result.endsWith('/')) {
		result += '/';
	}
	return result;
}

bool IsSafeDirectoryName(const QString &name) {
	return !name.isEmpty()
		&& name != u"."_q
		&& name != u".."_q
		&& !name.contains(QLatin1Char('/'))
		&& !name.contains(QLatin1Char('\\'))
		&& !name.contains(QLatin1Char(':'));
}

bool CopyTree(const QString &from, const QString &to) {
	if (!QDir().mkpath(to)) {
		return false;
	}
	auto iterator = QDirIterator(
		from,
		QDir::AllEntries | QDir::NoDotAndDotDot | QDir::Hidden | QDir::System,
		QDirIterator::Subdirectories);
	const auto prefixLength = from.size();
	while (iterator.hasNext()) {
		iterator.next();
		const auto info = iterator.fileInfo();
		auto target = to + iterator.filePath().mid(prefixLength);
		if (info.isSymLink()) {
			if (!QFile::link(info.symLinkTarget(), target)) {
				return false;
			}
		} else if (info.isDir()) {
			if (!QDir().mkpath(target)) {
				return false;
			}
		} else if (info.isFile()) {
			if (!QFile::copy(iterator.filePath(), target)) {
				return false;
			}
		}
	}
	return true;
}

#if defined Q_OS_WIN
void RemoveLegacyShortcuts(bool ayuGram) {
	const auto name = ayuGram
		? u"AyuGram"_q
		: u"SleepyGram"_q;
	const auto appData = qEnvironmentVariable("APPDATA");
	if (!appData.isEmpty()) {
		const auto programs = appData
			+ u"/Microsoft/Windows/Start Menu/Programs/"_q;
		QDir(programs + name + u" Desktop"_q).removeRecursively();
		QFile::remove(programs + name + u".lnk"_q);
		const auto taskbar = appData
			+ u"/Microsoft/Internet Explorer/Quick Launch/User Pinned/TaskBar/"_q;
		QFile::remove(taskbar + name + u".lnk"_q);
		QFile::remove(taskbar + name + u" Desktop.lnk"_q);
	}
	const auto desktop = QStandardPaths::writableLocation(
		QStandardPaths::DesktopLocation);
	if (!desktop.isEmpty()) {
		QFile::remove(desktop + '/' + name + u".lnk"_q);
	}
}
#else
void RemoveLegacyShortcuts(bool) {
}
#endif

} // namespace

std::vector<LegacyDirectory> LegacyDirectories() {
#if defined Q_OS_WIN || defined Q_OS_MACOS
	return {
		{ AppDataNameOld.utf16(), false },
		{ u"AyuGram Desktop"_q, true },
	};
#else
	return {
		{ u"SleepyGramDesktop"_q, false },
		{ u"AyuGramDesktop"_q, true },
	};
#endif
}

Result MigrateLegacyData(
		const QString &targetDir,
		const QString &workingDataPath) {
	return MigrateLegacyData(
		targetDir,
		workingDataPath,
		LegacyDirectories());
}

Result MigrateLegacyData(
		const QString &targetDir,
		const QString &workingDataPath,
		const std::vector<LegacyDirectory> &legacyDirectories) {
	Result result;
	const auto target = NormalizedDirectory(targetDir);
	const auto workingData = NormalizedDirectory(workingDataPath);
	const auto slash = workingData.lastIndexOf('/', workingData.size() - 2);
	if (target.isEmpty()
		|| workingData.isEmpty()
		|| slash <= 0
		|| target != workingData) {
		return result;
	}
	const auto parent = workingData.left(slash + 1);
	const auto targetData = target + u"tdata"_q;
	if (QFileInfo::exists(targetData)) {
		return result;
	}
	for (const auto &legacy : legacyDirectories) {
		if (!IsSafeDirectoryName(legacy.name)) {
			continue;
		}
		const auto source = parent + legacy.name + '/';
		if (source == target) {
			continue;
		}
		const auto sourceData = source + u"tdata"_q;
		if (!QFileInfo(sourceData).isDir()) {
			continue;
		}
		result.found = true;
		result.source = source;
		if (!QDir().mkpath(target)) {
			result.error = u"Could not create the SAGA data directory."_q;
			return result;
		}
		if (!QDir().rename(sourceData, targetData)) {
			if (!CopyTree(sourceData, targetData)) {
				QDir(targetData).removeRecursively();
				result.error = u"Could not copy legacy profile data."_q;
				return result;
			}
			if (!QDir(sourceData).removeRecursively()) {
				result.error = u"Legacy data was copied, but the old tdata could not be removed."_q;
			}
		}
		result.migrated = true;
		if (!QDir(source).removeRecursively() && result.error.isEmpty()) {
			result.error = u"The legacy profile directory was not fully removed."_q;
		}
		RemoveLegacyShortcuts(legacy.ayuGram);
		return result;
	}
	return result;
}

} // namespace Core::SagaMigration