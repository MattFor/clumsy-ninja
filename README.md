# Clumsy Ninja

[![CI](https://github.com/MattFor/clumsy-ninja/actions/workflows/ci.yml/badge.svg)](https://github.com/MattFor/clumsy-ninja/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![|](https://img.shields.io/badge/-6e7681?style=flat)
[![Discord](https://img.shields.io/badge/Discord-5865F2?logo=discord&logoColor=white)](https://discord.gg/T2yNra8A9x)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/mattfor)

Patches a copy of Clumsy Ninja for Android: touch fixes, 60 or 120 frames per second, and a save backup.

![Clumsy Ninja on an Android phone: the ninja with his name under the level bar, the name editor, the outfits, and the gem store](docs/images/showcase.png)

## Features

- A patcher app makes the game on the phone from the player's own copy. It needs no computer.
- A new game starts on Android 13 and later. Without the patch, the game asks for a storage permission that Android never grants.
- A touch lands under the finger, also on a phone with a camera cutout, and the camera follows a drag without jumps.
- The game runs at up to 120 frames per second, and the menus move at that rate too. A start takes about 3 seconds, and a return shows no loading screen.
- The ninja can get a name, and a tap on a reached belt of the Ninja Path plays its ceremony again.
- Reminders arrive and photos open again. Current Android versions had stopped both.
- No window about packs, sales or a rating opens by itself.
- Hold the icon of the game for **Back up save** and **Restore save**.

[docs/details.md](docs/details.md) has the measurements and says how each part works.

## Requirements

- The player's own Clumsy Ninja 1.33.5: the APK and its `main.*.obb` file
- A 64-bit ARM phone with Android 8 or later. The patcher app needs Android 13.

To patch on a computer: Python 3, a JDK (`keytool`), the Android build-tools (`zipalign`, `apksigner`) and `adb`.

## Install

Download [clumsy-ninja-patcher.apk](https://github.com/MattFor/clumsy-ninja/releases/latest/download/clumsy-ninja-patcher.apk) and open it on the phone. It holds no file of the game: it asks for the original APK and the OBB file, builds the game and hands it to Android's installer. Keep the app, because it has the signing key for updates. **Clear storage** also deletes the key.

> [!CAUTION]
> Android installs the patched copy only after the original is removed. That deletes the progress made so far.

To patch on a computer:

```sh
git clone https://github.com/MattFor/clumsy-ninja
cd clumsy-ninja
./install
```

`./install` links `clumsy-ninja-patch` into `~/.local/bin`. Keep the clone: the link points into it.

## Usage

```sh
adb shell pm path --user 0 com.naturalmotion.clumsyninja    # prints package:/data/app/…/base.apk
adb pull /data/app/…/base.apk
adb pull /sdcard/Android/obb/com.naturalmotion.clumsyninja obb
clumsy-ninja-patch base.apk patched.apk --fps 120 --name-editor obb/main.*.obb
```

Long play at 120 frames per second is not tested, and `--fps 60` is not measured on a device.

## Removal

```sh
./install --remove
```

This removes the link. The signing key stays in `~/.local/share/clumsy-ninja-patch`.

## License

MIT, see [LICENSE](LICENSE). By [MattFor](https://github.com/MattFor).
