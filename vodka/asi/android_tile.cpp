// SPDX-License-Identifier: GPL-3.0-or-later
#include "android_tile.hpp"
#include <windows.h>

// Only the script tick calls GameUI. Plugin shutdown runs on a different
// thread, where VISE rejects all game natives. This ASI is process-pinned.
extern "C" const vise_host_api_v1 *android_host();
extern "C" bool android_tick(bool playable) {
    static ifruit::AndroidTile tile;
    const auto host = android_host();
    if (!host) return false;
    const auto get = tile.id ? nullptr : std::bit_cast<ifruit::AndroidTile::GetUI>(
        GetProcAddress(GetModuleHandleW(L"vise_core.dll"), "vise_core_get_gameui_api"));
    const auto held = [](int vk) { return (GetAsyncKeyState(vk) & 0x8000) != 0; };
    const bool keys = playable && tile.session.owner;
    return tile.tick(host, get, GetTickCount64(), playable, keys && held(VK_RETURN),
                     keys && (held(VK_ESCAPE) || held(VK_BACK)));
}
