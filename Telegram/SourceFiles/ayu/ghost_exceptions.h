/*
This file is part of SleepyGram Desktop.

For license and copyright information please follow this link:
https://github.com/slpkbt/SleepyGram/blob/dev/LEGAL
*/
#pragma once

#include "base/basic_types.h"

#include <algorithm>
#include <cstdint>
#include <vector>

class History;
class GhostModeAccountSettings;

namespace Main {
class Session;
} // namespace Main

namespace Ayu::GhostExceptions {

struct Selection {
	std::vector<uint64> peerIds;
	std::vector<int> folderIds;
};

template <typename InFolder>
[[nodiscard]] bool Matches(
		uint64 peerId,
		const Selection &selection,
		InFolder &&inFolder) {
	if (std::binary_search(
			selection.peerIds.begin(),
			selection.peerIds.end(),
			peerId)) {
		return true;
	}
	for (const auto folderId : selection.folderIds) {
		if (inFolder(folderId)) {
			return true;
		}
	}
	return false;
}

[[nodiscard]] inline std::vector<uint64> TogglePeer(
		std::vector<uint64> peerIds,
		uint64 peerId) {
	if (!peerId) {
		return peerIds;
	}
	const auto i = std::find(peerIds.begin(), peerIds.end(), peerId);
	if (i != peerIds.end()) {
		peerIds.erase(i);
	} else {
		peerIds.push_back(peerId);
	}
	std::sort(peerIds.begin(), peerIds.end());
	peerIds.erase(std::unique(peerIds.begin(), peerIds.end()), peerIds.end());
	return peerIds;
}

[[nodiscard]] Selection SelectionFrom(const GhostModeAccountSettings &settings);
[[nodiscard]] bool HonestFor(not_null<Main::Session*> session, uint64 peerId);
[[nodiscard]] bool HonestFor(not_null<History*> history);
[[nodiscard]] bool ShouldSendUploadProgress(
	not_null<Main::Session*> session,
	not_null<History*> history);

} // namespace Ayu::GhostExceptions
