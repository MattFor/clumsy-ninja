# Details

Clumsy Ninja for Android went offline-only in 2018. Its sign-in fails and its cloud save does nothing, so the
progress lives only on the phone. On a current phone the game has more problems. This page covers each.

Everything here is for build 1.33.5 of `com.naturalmotion.clumsyninja` on a 64-bit ARM phone. A patched copy needs Android 8 or later.

## The storage permission screen never goes away

At its first start the game asks for the storage permission until it gets it. Android 13 and later never grant that
permission, so a new install stops at this screen.

Every patched copy starts without the question. The game keeps its data file and its save in its own folders, which need
no permission. The patch tells the game that it has the permission, and removes the permission from the manifest.

A photo from the game goes to `DCIM/Camera`. Android 11 and later allow that without a permission. On
Android 8 to 10 the photo stays in the photo book of the game and does not reach the gallery.

The Google Play copy still asks. Grant it the permission over adb, and again after every reinstall:

```sh
adb shell pm grant --user 0 com.naturalmotion.clumsyninja android.permission.READ_EXTERNAL_STORAGE
adb shell pm grant --user 0 com.naturalmotion.clumsyninja android.permission.WRITE_EXTERNAL_STORAGE
```

## A touch lands above the finger

The game draws for the whole display. On a phone with a camera cutout, Android keeps a full-screen window below the
cutout. So the picture is squeezed into the smaller window, and the touch position is not. The error grows towards
the bottom of the screen.

On a Galaxy S24 Ultra the picture is 3120 pixels high and the window was 2991. A touch near the bottom landed 124
pixels above the finger.

Every patched copy has the fix: the game window covers the cutout, so the picture and the touch match. The patch adds
one small class as `classes2.dex` and names it as the application class in the manifest. The game's own classes move to
`classes4.dex`. The class sets the cutout
mode of the game window to `shortEdges`. Its source is in `src/`.

Checked on that phone with Android 17: the window is 3120 pixels high and the picture is shown at its own size.
`clumsy-ninja-patch base.apk patched.apk` with no option makes a copy that has only the touch fixes: this one and the
next.

## A drag moves the camera in jumps

The game ignores a finger move that is shorter than 2% of the screen, measured from the last move it took. That is 29
pixels across and 62 pixels up and down on a 1440x3120 display. So the camera follows a drag in jumps, most visibly up
and down. At 120 frames per second, a steady drag moved the camera on every eighth or ninth frame.

Every patched copy keeps the check for the first move of a touch, where it tells a drag from a tap. After that it takes
every move. The camera then moves on every frame of a drag, and grabbing the ninja follows the finger the same way.

## Every return to the game shows a loading screen

While the home screen or another app is in front, the game keeps its graphics and sound in memory. It still shows a
loading screen for a few seconds at the return. Behind it, the game moves the ninja into a new activity, such as sleep
or yoga, and catches up on the time in between.

Every patched copy skips that step after a break of less than 30 minutes. The ninja goes on with what he was doing, and
an open store or window stays open. The quest pause timer and the XP boost icon come back as before. After 30 minutes or
more, the game shows the loading screen and a new activity as before.

## The screen turns off, or dark mode restarts the game

The game can keep the screen on, but nothing in it ever asks for that. Every patched copy keeps the screen on while the
game is open. An open game uses the battery until it is closed.

Android also starts the game's activity again when dark mode changes or a Bluetooth keyboard connects. The manifest of a
patched copy tells Android that the game goes on through these changes.

On a Galaxy S24 Ultra with Android 17 the screen stays on. The change for dark mode and keyboards is not tested on a
phone yet.

## The game takes a minute to start

Measured on a Galaxy S24 Ultra with Android 17 and Battery Saver on, from a tap on the icon to the game: a copy made
with `--fps 120` took 57 seconds, and a copy at 30 frames per second took 7.

The engine draws each frame inside a lock on the graphics device. It sleeps outside that lock only to keep the frame
limit. The loading thread needs the same lock for each texture it sends to the graphics chip. Above 30 frames per
second, the loading screen holds the lock nearly all the time, and the loading thread waits.

Before the first frame, the engine waits for Android. Each time the window is not ready, it sleeps half a second.
While the game is paused, it leaves its event loop only after a full second with no events. Together that gave about 3
seconds of black at each start. A return from another app froze the last frame, then showed a second of black.

Every patched copy draws the loading screen at 30 frames per second, as the game shipped; play keeps the higher rate.
The engine also wakes up when the next event arrives, not after a fixed wait. A start now takes about 3 seconds on the
same phone: half a second of black, then the logo and the loading bar. A return from another app shows the game at
once. Most of the rest is the game unpacking its data.

## The game runs at 30 frames per second

The engine steps at a fixed rate, whatever the display can do. `FrameManager::s_mode` in `libClumsyNinja.so` selects
it, and the game ships with the slowest value:

| Mode | Step                | Frame limit |
|------|---------------------|-------------|
| 2    | fixed 30 Hz         | 30          |
| 1    | fixed 60 Hz         | 60          |
| 0    | the real frame time | 60          |

Nothing in the library writes the mode after start-up, so `clumsy-ninja-patch` changes its initial value in the patched
copy. `--fps 60` selects mode 1. `--fps 120` selects mode 0 and raises the frame limit to 120.

The menus have a rate of their own: the UI library runs their files at 30 frames per second. The scripts that slide,
fade and drag the menus ran only that often, so a menu still moved in steps of 33 milliseconds. A copy made with
`--name-editor` runs these scripts at each frame of the game. On a Galaxy S24 Ultra with `--fps 120`, the Ninja Path
moved 30 times per second before, and 84 to 109 times after. The scripts read the clock, so a slide takes as long as
before. One picture of the story book counted frames in place of time, and the tool changes its script.

Other movements are drawn into the UI files, such as the window of a new level. They have a fixed place for each of the
30 frames. The patch shows each object between its last two places, so a movement is one frame (33 milliseconds) late.
The frames, their sounds and their scripts stay where they were. A jump stays a jump: the patch leaves out a long step
of an object that stood still, a very long step, and the first frame of a loop. The code is in `src/smooth.c`.

```sh
adb shell pm path --user 0 com.naturalmotion.clumsyninja   # prints package:/data/app/…/base.apk
adb pull /data/app/…/base.apk
adb pull /sdcard/Android/obb/com.naturalmotion.clumsyninja obb
clumsy-ninja-patch base.apk patched.apk --fps 60 --free-store
```

The tool needs Python 3, a JDK (`keytool`) and the Android build-tools (`zipalign`, `apksigner`) on `PATH` or under
`ANDROID_HOME`. It checks the library's hash first and refuses any other build. It signs the result with a key of its
own, kept in `~/.local/share/clumsy-ninja-patch/key.jks`. Keep that file: a later copy must carry the same signature.

Measured on a Galaxy S24 Ultra with Android 17 and a 120 Hz display: 30 frames per second before the patch, 118 with
`--fps 120`.

> [!WARNING]
> Mode 0 ties the physics to the real frame time, and the game never shipped with it. Long play at 120 is not tested
> yet. `--fps 60` is not measured on a device.

Without `--name-editor`, the menus stay at 30 frames per second. Each menu is a Scaleform movie with its own frame rate in the data file. Its
tweens run on time, so a higher rate makes them smoother. But most menus also hold timeline animations, which advance
one step per frame: at 120 they would run four times too fast.

## The store refuses every purchase

The game went offline in 2018, and Google Play no longer sells its purchases. Each one ends in "In-App Purchases are
currently disabled on your device".

`--free-store` grants the purchase instead, with the game's own code for a completed purchase: the gems, coins or items
arrive, and the game shows "Purchase successful". Checked on the phone: a gem pack and a coin pack in a row, and both
amounts were still there after a restart.

## The ninja's name cannot be changed

The game has an editor for the ninja's name, but its title bar and its button stay above the top edge of the screen.
No screen shows the name: the belt screen says "You".

`--name-editor` lets the title bar in and shows the name under the level bar and on the belt screen. The option needs
the data file of the game, which the commands above copy into `obb`:

```sh
clumsy-ninja-patch base.apk patched.apk --fps 120 --free-store \
    --name-editor obb/main.13300053.com.naturalmotion.clumsyninja.obb
```

1. Tap the arrow at the bottom right, then the button with the ninja.
2. The "Customisation" title bar slides in at the top left. Tap the pencil on it.
3. Type a name and confirm. The name replaces the title.
4. Close the screen. The name is now under the level bar. A tap on the level bar hides it while the XP numbers show.

The belt screen opens each time the ninja reaches a new belt, first at level 3. The name replaces "You" there.

- A name has 14 characters at most. On the belt screen, a name of more than 7 characters gets a smaller font. A
  name with many wide letters, such as `W`, can still be cut off at the edges there.
- Only plain letters, digits and signs stay (ASCII). The patch removes every other character, such as `ł` or `é`. With
  one of those in the name, the game would refuse its own save at the next start and replace it with a new one.
- A save from before the patch keeps working. The game gives every new save the name "Ninja!". Until another name
  is chosen, the title is "Customisation", the belt screen says "You" and nothing is under the level bar. To get this back,
  enter `Ninja!`.

The tool reads four screens from the data file, changes their scripts and puts them into the APK. The data file itself
stays as it is, on the computer and on the phone. The game looks for a file in the data file first and in the APK after
that, so the patch swaps the two.

## The save cannot be copied

The save is in `/sdcard/Android/data/com.naturalmotion.clumsyninja/files`. The game creates that folder for itself
alone: adb, USB file transfer and file managers cannot open it, and the Google Play copy forbids `adb backup`.

Every patched copy can back up its own save:

1. Start the game once, so that Android adds the entries to its icon. Leave the game with the Home key: it saves then.
2. Hold the icon of the game and tap "Back up save". Choose a place for the zip file.
3. To put a backup back, hold the icon and tap "Restore save". Choose the file and confirm. The game closes, and the
   progress that was in it is lost.

A backup holds the progress, the coins and gems, the purchases, the name and the photos. It is about 2.5 MB with one
photo. The shader cache stays out of it, so the first start after a restore builds that again. The game checks its save
against an ID that it made at its first start. That ID is in the backup too, so a backup also works after a reinstall
and on another phone.

A computer can do the same over adb:

```sh
save=content://com.naturalmotion.clumsyninja.saves
adb exec-out content read --user 0 --uri $save/save > clumsy-ninja-save.zip    # back up
adb shell content write --user 0 --uri $save/save < clumsy-ninja-save.zip      # restore, in two steps
adb shell content call --user 0 --uri $save --method restore
```

The source of this part is in `src/port/saves`. The tool adds it as `classes3.dex`, with one screen and two providers in
the manifest. Only adb can use the provider for the computer. The code asks for no permission.

`--debuggable` stays for `adb backup` and a debugger. A backup does not need it.

## A belt ceremony plays only once

The Ninja Path shows all belts, but the ceremony of a belt plays only on the day the ninja gets it. On a copy made with
`--name-editor`, a tap on a reached belt closes the path and plays that ceremony. After it, the path opens again at that
belt. A tap on a belt that is not reached does nothing. The game opens the path only after a level with a new belt.

An info button in the header of the path opens a window with one sentence about the replay. A tap at any place or the
Back button closes it. The button is the round "i" of the game's camera screen, and the window is the game's own small
one. The tool takes the picture of the button from the data file and adds the sentence to the text table of the game, in
its five languages: English, French, German, Italian and Spanish.

The game gives the rewards of a level first and then puts three events in a queue: the smoke, the ceremony and the path.
The replay puts only these three in the queue. Three steps of the ceremony stay out of it: the message about a new level
to the rest of the game, the belt for the inventory, and the picture for sharing. The save stays as it was.

## The Ninja Path opens at the wrong level

After a new belt, the path scrolls to the level of the ninja. Its script divides the height of the screen by the scale
of the screen, but the game sets that scale one step later. With a scale of 2, as on a Galaxy S24 Ultra, the path stops
14 levels too high. On a copy made with `--name-editor`, the script sets the scale first.

## The tips of the loading screen are cut off

The loading screen is made for a screen of 2:3 up to 9:16. Its picture and its texts have a scale that fits the height.
On a screen of 9:19.5, only 473 of the 578 units of a line are visible. On a copy made with `--name-editor`, the tip and
the line about the privacy policy get a scale that fits the width.

## Windows with offers open by themselves

The data of the game describes 89 windows that open after a level-up, a start or a purchase: packs, sales and items.
Another one asks for a rating. Their server and their sales are gone.

In every patched copy, none of them opens by itself. The store, its packs and the settings page work as before. The
windows of the story, the daily gift and the question for missing gems also stay.

That question opens after a purchase with too few gems or coins, and it lists three packs. With `--name-editor` it lists
none: it says what is missing, and its button "Show more" opens the store.

## No reminder arrives

The game can remind the player of a tired ninja, a finished repair or a new gift. Five changes in Android stopped that:

- Android 13 wants a permission for notifications that the game never asks for.
- Android 12 refuses the kind of alarm that the game plans.
- Android 8 no longer gives such an alarm to a game that is closed.
- Android 8 also stops a closed game from the start of a service, which the game used to show the reminder.
- Android 8 shows no notification without a channel.

Every patched copy has a new class for the reminders, in the place of the game's class of the same name. Its source is in
`src/org/naturalmotion/NmgSystem`, and the tool adds it as `classes.dex`. The game still decides what to say and when.
Android asks for the permission after a "Yes" to the game's own question about reminders, or at the next start when the
game already has its answer. After one "no" the game does not ask again and shows no reminders. The settings of Android
for the app can turn them on later. The class plans the reminders again after a restart of the phone and after an update of the
game. They can be some minutes late, because Android groups the alarms of closed apps.

The messages from the servers of the game are gone for good.

## A saved photo looks damaged

The game copies a photo to `DCIM/Camera` and then adds an entry with the path of that file to Android's list of pictures.
Android 10 and later do not let an app set the path. The entry gets a number as its name and has no file, so the gallery
shows a damaged picture. The photo itself is complete, but it stays out of the gallery until Android scans the storage
again.

Every patched copy asks Android to scan the new file and adds no entry of its own. The photo is in the gallery at once.

The photos also had a wrong ending: JPEG data in a file with the name of a PNG. Some apps refuse such a file. Every
patched copy names the file `.jpg`. An older photo is complete: rename it from `.png` to `.jpg`.

## What the settings page shows

The page ends with the revision and the build version of the game. Every patched copy adds the release of this tool and a
button that opens `ko-fi.com/mattfor` in the browser. The original credits stay as they are.

## Patcher app

Each release has `clumsy-ninja-patcher.apk`. It makes the patched copy on a phone with Android 13 or later, without a
computer and without a network. It holds no file of the game. The player brings two files, and the app checks both:

| File                                              | Size              | SHA-256                                                            |
|---------------------------------------------------|-------------------|--------------------------------------------------------------------|
| APK of version 1.33.5                             | 27,602,986 bytes  | `9f5a95d50e0e68e9c04754be2ecbc466a7eb958a15411b5c08a773bc8b46957d` |
| `main.13300053.com.naturalmotion.clumsyninja.obb` | 157,213,966 bytes | `4dfbc58b0b5379a235de5ae467ae94f0671eeb2a06cd847747663a931cb29173` |

The copy runs at 120 frames per second and has its data file inside. The app needs about 700 MB of free storage while it
builds.

[Patcher apps](https://github.com/MattFor/android-game-ports/blob/master/docs/details.md#patcher-apps) in Android Game
Ports has the steps, the questions that Android and Google Play Protect ask, and what a scan sends to Google. The
signing key stays in the app, so keep it for updates.

`--data-inside` puts the data file into the APK. No app may write into the data folder of another one, so the game itself
copies the file there at its first start. The data then takes its 157 MB twice.

`patcher/clumsy-ninja/recipe` says what the app copies from the original and what it changes. The scripts of
[android-game-ports](https://github.com/MattFor/android-game-ports) make the recipe and the app. Make the recipe again
after each change of `bin/` and for each release:

```sh
.github/bump-version X.Y.Z    # writes the version first, then asks for the recipe
EDITION_VERSION=X.Y.Z ../../bash/android-game-ports/patcher/recipe "$PWD/patcher/clumsy-ninja" GAME_APK
```

## Install the patched copy

> [!CAUTION]
> The patched copy has another signature than the Google Play copy, so Android wants the old one removed first. That
> deletes the progress made so far, and nothing can save it from the Google Play copy.

```sh
adb uninstall com.naturalmotion.clumsyninja
adb install --user 0 patched.apk
adb shell mkdir -p /sdcard/Android/obb/com.naturalmotion.clumsyninja
adb push obb/. /sdcard/Android/obb/com.naturalmotion.clumsyninja/
```

A copy made with `--data-inside` needs only the first two commands. For the others, push the data file before the first start: Android gives it to the game then. The game deletes a data file that it
cannot open, so keep the copy on the computer. To go back, remove the patched copy and install the game from Google Play
again.

A later patched copy that has the same signing key installs over the first one, and the progress stays:
`adb install -r --user 0 patched.apk`.
