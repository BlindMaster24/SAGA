/*
This file is part of SAGA Desktop.

For license and copyright information please follow this link:
https://github.com/BlindMaster24/SAGA/blob/dev/LEGAL
*/
#pragma once

#include <QtCore/QString>

#include <vector>

namespace Core::SagaMigration {

struct Result {
	bool found = false;
	bool migrated = false;
	QString source;
	QString error;
};

struct LegacyDirectory {
	QString name;
	bool ayuGram = false;
};

[[nodiscard]] std::vector<LegacyDirectory> LegacyDirectories();

[[nodiscard]] Result MigrateLegacyData(
	const QString &targetDir,
	const QString &workingDataPath);

[[nodiscard]] Result MigrateLegacyData(
	const QString &targetDir,
	const QString &workingDataPath,
	const std::vector<LegacyDirectory> &legacyDirectories);

} // namespace Core::SagaMigration