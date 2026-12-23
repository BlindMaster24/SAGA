#include "base/basic_types.h"
#include "core/saga_data_migration.h"

#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QTemporaryDir>

#include <cstdio>
#include <utility>
#include <vector>

namespace {
int Failures = 0;

void Check(bool condition, const char *what) {
	if (!condition) {
		++Failures;
		std::fprintf(stderr, "FAIL: %s\n", what);
	}
}

bool WriteFile(const QString &path, const QByteArray &data) {
	if (!QDir().mkpath(QFileInfo(path).absolutePath())) {
		return false;
	}
	QFile file(path);
	return file.open(QIODevice::WriteOnly | QIODevice::Truncate)
		&& file.write(data) == data.size();
}

QByteArray ReadFile(const QString &path) {
	QFile file(path);
	if (!file.open(QIODevice::ReadOnly)) {
		return {};
	}
	return file.readAll();
}

QString LegacyPath(const QString &root, const QString &name) {
	return root + '/' + name;
}

void TestLegacyDirectoryPriority() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto working = root + u"/SAGA Desktop/"_q;
	const auto directories = Core::SagaMigration::LegacyDirectories();
	Check(directories.size() >= 2, "legacy directories are exposed");
	if (directories.size() < 2) {
		return;
	}
	Check(!directories[0].ayuGram, "SleepyGram keeps priority");
	Check(directories[1].ayuGram, "AyuGram is the fallback");
	const auto sleepy = LegacyPath(root, directories[0].name);
	const auto ayu = LegacyPath(root, directories[1].name);
	Check(WriteFile(sleepy + u"/tdata/profile.bin"_q, "sleepy"), "write SleepyGram tdata");
	Check(WriteFile(sleepy + u"/marker.txt"_q, "keep"), "write SleepyGram marker");
	Check(WriteFile(ayu + u"/tdata/profile.bin"_q, "ayu"), "write AyuGram tdata");
	const auto result = Core::SagaMigration::MigrateLegacyData(working, working);
	Check(result.found, "SleepyGram profile is found");
	Check(result.migrated, "SleepyGram profile is migrated");
	Check(result.error.isEmpty(), "migration succeeds without an error");
	Check(result.source.endsWith(directories[0].name + u'/'), "migration reports the SleepyGram source");
	Check(ReadFile(working + u"/tdata/profile.bin"_q) == QByteArray("sleepy"), "SleepyGram data moved");
	Check(!QDir(sleepy).exists(), "legacy SleepyGram folder was removed");
	Check(ReadFile(ayu + u"/tdata/profile.bin"_q) == QByteArray("ayu"), "AyuGram profile stays untouched");
}

void TestAyuGramFallback() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto working = root + u"/SAGA Desktop/"_q;
	const auto directories = Core::SagaMigration::LegacyDirectories();
	if (directories.size() < 2) {
		return;
	}
	const auto ayu = LegacyPath(root, directories[1].name);
	Check(WriteFile(ayu + u"/tdata/profile.bin"_q, "ayu"), "write AyuGram tdata");
	const auto result = Core::SagaMigration::MigrateLegacyData(working, working);
	Check(result.found && result.migrated, "AyuGram fallback migrates");
	Check(result.source.endsWith(directories[1].name + u'/'), "migration reports the AyuGram source");
	Check(ReadFile(working + u"/tdata/profile.bin"_q) == QByteArray("ayu"), "AyuGram data moved");
	Check(!QDir(ayu).exists(), "legacy AyuGram folder was removed");
}

void TestExistingTargetIsSkipped() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto working = root + u"/SAGA Desktop/"_q;
	const auto directories = Core::SagaMigration::LegacyDirectories();
	if (directories.empty()) {
		return;
	}
	const auto sleepy = LegacyPath(root, directories[0].name);
	Check(WriteFile(working + u"/tdata/existing.bin"_q, "current"), "write current tdata");
	Check(WriteFile(sleepy + u"/tdata/profile.bin"_q, "sleepy"), "write legacy tdata");
	const auto result = Core::SagaMigration::MigrateLegacyData(working, working);
	Check(!result.found && !result.migrated, "existing target skips migration");
	Check(ReadFile(working + u"/tdata/existing.bin"_q) == QByteArray("current"), "current tdata is preserved");
	Check(ReadFile(sleepy + u"/tdata/profile.bin"_q) == QByteArray("sleepy"), "legacy source is preserved");
	Check(!QFileInfo::exists(working + u"/tdata/legacy.bin"_q), "no legacy file was injected");
}

void TestCustomWorkingDirectoryIsSkipped() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto working = root + u"/Portable/SAGA Desktop/"_q;
	const auto target = root + u"/Other/SAGA Desktop/"_q;
	const auto directories = Core::SagaMigration::LegacyDirectories();
	if (directories.empty()) {
		return;
	}
	const auto sleepy = root + u"/Portable/"_q + directories[0].name;
	Check(WriteFile(sleepy + u"/tdata/profile.bin"_q, "portable"), "write portable legacy tdata");
	const auto result = Core::SagaMigration::MigrateLegacyData(target, working);
	Check(!result.found && !result.migrated, "non-default working directory skips migration");
	Check(ReadFile(sleepy + u"/tdata/profile.bin"_q) == QByteArray("portable"), "portable source is preserved");
	Check(!QFileInfo::exists(target + u"/tdata"_q), "unrelated target was not populated");
}

void TestFailurePreservesSource() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto target = root + u"/SAGA Desktop"_q;
	const auto directories = Core::SagaMigration::LegacyDirectories();
	if (directories.empty()) {
		return;
	}
	const auto sleepy = LegacyPath(root, directories[0].name);
	Check(WriteFile(sleepy + u"/tdata/profile.bin"_q, "source"), "write legacy tdata");
	Check(WriteFile(target, "not a directory"), "block the target directory");
	const auto result = Core::SagaMigration::MigrateLegacyData(target, target);
	Check(result.found, "legacy profile is found");
	Check(!result.migrated, "blocked target does not report migration");
	Check(!result.error.isEmpty(), "blocked target reports an error");
	Check(ReadFile(sleepy + u"/tdata/profile.bin"_q) == QByteArray("source"), "source survives failure");
	Check(ReadFile(target) == QByteArray("not a directory"), "blocking file is preserved");
}

void TestUnsafeLegacyNamesAreIgnored() {
	QTemporaryDir temp;
	Check(temp.isValid(), "temporary directory is available");
	const auto root = temp.path();
	const auto working = root + u"/SAGA Desktop/"_q;
	Check(WriteFile(root + u"/outside/tdata/secret.bin"_q, "secret"), "write outside tdata");
	Check(WriteFile(root + u"/evil/tdata/evil.bin"_q, "evil"), "write sibling tdata");
	const auto legacy = std::vector<Core::SagaMigration::LegacyDirectory>{
		{ u".."_q, false },
		{ u"../outside"_q, false },
		{ u"../evil"_q, false },
		{ u"nested/path"_q, false },
		{ u"C:drive"_q, false },
		{ QString(), false },
	};
	const auto result = Core::SagaMigration::MigrateLegacyData(working, working, legacy);
	Check(!result.found && !result.migrated, "unsafe legacy names are ignored");
	Check(ReadFile(root + u"/outside/tdata/secret.bin"_q) == QByteArray("secret"), "outside data is untouched");
	Check(ReadFile(root + u"/evil/tdata/evil.bin"_q) == QByteArray("evil"), "sibling data is untouched");
	Check(!QFileInfo::exists(working + u"/tdata"_q), "no data was migrated from unsafe names");
}

} // namespace

int main() {
	TestLegacyDirectoryPriority();
	TestAyuGramFallback();
	TestExistingTargetIsSkipped();
	TestCustomWorkingDirectoryIsSkipped();
	TestFailurePreservesSource();
	TestUnsafeLegacyNamesAreIgnored();
	if (Failures) {
		std::printf("SAGA_MIGRATION_TESTS_FAIL: %d failure(s)\n", Failures);
		return 1;
	}
	std::printf("SAGA_MIGRATION_TESTS_PASS\n");
	return 0;
}