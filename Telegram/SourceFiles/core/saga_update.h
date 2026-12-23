#pragma once

#include <QtCore/QStringList>

#include <optional>

namespace Core {

[[nodiscard]] bool CanInstallSagaUpdate();
[[nodiscard]] bool IsSagaUpdateBusy();
[[nodiscard]] bool RequestSagaUpdate(const QString &package, quint32 version);
[[nodiscard]] std::optional<int> CheckSagaUpdateStartup(
	const QString &executable,
	const QStringList &arguments,
	int argc,
	char **argv);
[[nodiscard]] std::optional<bool> LaunchRequestedSagaUpdate();
[[nodiscard]] bool RestartSAGA(
	const QString &executable,
	const QString &workdir,
	const QStringList &flags);

} // namespace Core
