# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.4.0] - 05:59 CET 27-12-2026

### Added

- `clumsy-ninja-patcher.apk` makes the patched game on the phone from the player's own APK and OBB file. It needs no
  computer and holds no file of the game.
- `--data-inside` puts the data file of the game into the APK. The phone then needs no second file.
- A tap on a reached belt of the Ninja Path plays the ceremony of that belt again. The replay gives no rewards and
  changes nothing in the save. An info button on the path explains it. This is part of `--name-editor`.
- The settings page has a button for `ko-fi.com/mattfor` in place of a line of text.

### Changed

- With `--name-editor`, the menus and their windows move at the frame rate of the game. They moved in 30 steps per second
  at any `--fps`.
- Windows about packs, sales and a sign-in no longer open by themselves, and the game no longer asks for a rating. The
  store still opens from its button.
- With `--name-editor`, the window "You need more gems!" lists no packs. Its button opens the store.
- The version code goes up with each release, so a new patched copy installs over an older one with the same key.

### Fixed

- Reminders arrive on Android 8 and later, also after a restart of the phone. Android 13 and later ask for the
  permission once the game has its own "yes".
- A saved photo appears in the gallery at once. On Android 10 and later, the gallery showed a damaged picture in its place
  until the next scan of the phone. The file now also has the right ending, `.jpg` in place of `.png`.
- The Ninja Path opens at the level of the ninja, and after a replay at that belt. On a large screen it stopped 14 levels
  too high. This is part of `--name-editor`.
- The tips of the loading screen fit on tall screens. Their ends were outside the screen. This is part of
  `--name-editor`.

## [1.3.0] - 01:44 CET 22-12-2026

### Added

- `--name-editor` switches on the game's own editor for the ninja's name. The name is under the level bar and on the
  belt screen.
- Hold the icon of the game to back up or restore the save. A backup is one zip file and also works on another phone.
- The settings page of the game shows the release of this tool and a link to `ko-fi.com/mattfor`.

### Fixed

- A new install on Android 13 or later stopped at a question for the storage permission. The game now starts without it.
- The screen no longer turns off while the player watches the ninja.
- A change to dark mode or a new Bluetooth keyboard no longer restarts the game's window.

### Changed

- A patched copy needs Android 8 or later. On Android 8 to 10, a saved photo no longer reaches the gallery.
- A backup no longer needs `--debuggable`.
- A new signing key is readable by its owner alone.

## [1.2.0] - 02:05 CET 20-12-2026

### Fixed

- A copy made with `--fps` loaded slowly, up to a minute at 120 frames per second. It now starts in about 3 seconds.
- A return to the game no longer freezes the screen and then shows a black screen for a second.

### Changed

- Every patched copy shows the game sooner after a tap on the icon: half a second of black instead of three.

## [1.1.0] - 23:05 CET 19-12-2026

### Added

- Every patched copy comes back from the home screen without a loading screen after a break of less than 30 minutes.

## [1.0.0] - 21:48 CET 19-12-2026

### Added

- `clumsy-ninja-patch` patches a copy of Clumsy Ninja 1.33.5 for Android and signs the result with a key that it keeps.
- Every patched copy has a touch fix for phones with a camera cutout: a touch lands under the finger.
- Every patched copy moves the camera with the finger on every frame, not in jumps.
- `--free-store` makes every purchase in the store free.
- `--fps 60` and `--fps 120` lift the limit of 30 frames per second.
- `--debuggable` lets `adb backup` copy the save.
- POSIX `install` script.

[1.4.0]: https://github.com/MattFor/clumsy-ninja/releases/tag/v1.4.0
[1.3.0]: https://github.com/MattFor/clumsy-ninja/releases/tag/v1.3.0
[1.2.0]: https://github.com/MattFor/clumsy-ninja/releases/tag/v1.2.0
[1.1.0]: https://github.com/MattFor/clumsy-ninja/releases/tag/v1.1.0
[1.0.0]: https://github.com/MattFor/clumsy-ninja/releases/tag/v1.0.0
