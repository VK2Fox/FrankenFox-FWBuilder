# FrankenFox-FWBuilder

Native modular DM32 engineering builds for FrankenFox. The pinned firmware source remains in VK2Fox/FrankenFox; HamHub continues to host the protected configurator, flasher, CPS, simulator viewer and cache.

## Build
In HamHub Engineering, select the optional features and copy the 14-digit configuration ID. In this repository's Actions tab choose **FrankenFox modular engineering build**, Run workflow on main, and paste the ID into mask. Download the FF-modular artifact ZIP and import it into HamHub's builder. The ZIP contains the firmware binary, manifest, resolved options, licenses and matching simulator. Firmware is experimental and physical-radio validation is required. Back up firmware, calibration and codeplug before testing; retain your known-good recovery image.

The workflow checks dependencies, pinned source, native regressions, linker RAM, flash size, stack usage, resolved flags and matching simulator. Artifacts expire after two days. No production releases are changed.

For automatic submission from HamHub, its server-side FF_FWBUILDER_GITHUB_TOKEN must be a fine-grained GitHub credential scoped to this repository, with Actions read/write and metadata read. Do not commit or share the token. The existing Engineering authentication remains in force. Users without repository write access must use the authenticated HamHub API; a public GitHub repository alone does not grant workflow dispatch permissions.

Source baseline is deliberately unchanged from the existing modular prototype (v1.9, not the v1.9.1 standard live firmware). The schema must remain synchronized with HamHub until a versioned integration replaces the mirrored schema.

See [extended module engineering plan](docs/extended-modules.md) for the v2.1 branch. The current live 14-bit schema is unchanged on main.
