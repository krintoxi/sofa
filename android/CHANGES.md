# Sofa for Fire TV, Android TV and Google TV: what's new

The app's version is `versionName` in `app/build.gradle.kts`: `1.1.<build>`, where the build is GitHub's run number
(also its `versionCode`, which Sofa compares when it offers **Update the app**). Each build from `main` is on the
Releases page as `firetv-<build>`. Sofa's own changes are in [../CHANGES.md](../CHANGES.md).

## 1.1 (2026-12-11)

- **A video Android's player can't play now plays anyway.** When the device's player couldn't open a file (a picture
  its decoder can't take, a sound the TV refuses, a file it can't read), the app said "This video can't play here"
  and went back to the page. It now tells the page why, and the page's own player plays it, with Sofa converting it
  for that player. (The page has handled this since the Sofa box's player needed it; this app never told it.)
- **A dropped connection is tried again.** If Sofa stops answering while a video plays (Sofa restarting for an update,
  Wi-Fi dropping), the player opens it again where it was, three times. When Sofa is still gone, it stops there and
  keeps the place, so **Resume** starts from it.
- **The app says only what the video chip plays.** It used to count Android's software decoders too. A stick with a
  software HEVC decoder and no HEVC on its chip (the 2014 Fire TV stick's Android lists one) was told it plays HEVC,
  so Sofa sent HEVC films as they are, for the processor to decode: that should stutter at 1080p (not seen on a real
  stick; worked out from the decoder lists). It now also tells Sofa the tallest picture the chip takes (`maxh`), so a
  4K film on a 1080p stick is converted down instead of failing.
- **Sofa off, or at a new address: the app waits for it.** When Sofa doesn't answer, the start page says so and
  connects by itself as soon as it does (the TV switched on before the Sofa computer, or Sofa restarting). If the
  router gave the Sofa computer a new address, the app finds the same Sofa on the network by its id and opens it
  there. An app updated from 1.0 learns the id the first time it reaches Sofa after the update.
- **Fire OS 5:** a Sofa that didn't answer showed Android's own error page on 2015 and 2016 sticks (Android 5.1 tells
  apps in an older way, which the app didn't listen to). They now get the start page like everyone else.
- **Back on the start page leaves the app**, rather than going back to the page that didn't load. And Back from
  Sofa's Home after connecting doesn't return to the start page.
- **Tests:** the app's rules (which decoders count, what to do after each kind of error, which Sofa to reconnect to)
  are tested on every build (`app/src/test`). GitHub's Android TV emulator check now plays a film from its page's
  **Play** in Android's player, with its subtitles, checks that Sofa keeps its place, resumes it, and hands a video
  that can't play back to the page (`tv_check.py`).

## 1.0 (October and November 2026)

- 2026-11-14 (build 28): the Android TV and Google TV build (`uk.edgeventure.sofa.tv`), worked on an Android TV
  emulator by GitHub; the start page's address field opens for typing on OK.
- 2026-11-08 (build 17): Sofa's sign-in goes only to Sofa; a link to another site is shown as a QR code to open on a
  phone; another Sofa picked under Servers becomes the app's.
- 2026-10-30 (build 4): the first app: Sofa's TV pages and Android's own player. Sofa keeps it and installs it from
  Silk in one press.
