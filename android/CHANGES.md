# Sofa for Fire TV, Android TV and Google TV: what's new

The app's version is `versionName` in `app/build.gradle.kts`: `1.2.<build>`, where the build is GitHub's run number
(also its `versionCode`, which Sofa compares when it offers **Update the app**). Each build from `main` is on the
Releases page as `firetv-<build>`. Sofa's own changes are in [../CHANGES.md](../CHANGES.md).

## 1.2 (2026-12-22)

- **Live TV plays in Android's own player**, like films do. Up and down, or the remote's channel keys, change the channel:
  its number and name show at once, and it's tuned when the presses stop. The channels next to it are made ready ahead.
  When a channel doesn't answer, the same one from another of your lists is tried; when none does, the screen says so
  and up and down go on working. Sofa's channels of Internet Archive films play too, joined where they are, with each
  film's name. Needs Sofa 1.5.63 or newer; with an older Sofa, Live TV plays in the page as before.
- **Right and left skip every time.** The first skip opened the player's controls, and the next press moved the highlight
  in them instead of skipping again. Now each press skips, and the place shows on the screen.
- **Nothing goes on behind the home screen.** A TV app stays in memory for days after Home is pressed. A paused film used
  to keep the video chip and up to 144 MB, and save the same place to Sofa every 10 seconds, for as long as the app was
  there; the search for Sofa went on too. Now the player lets go of all of it and takes it up again when you're back,
  and the page's timers stop (music goes on playing).
- **Short of memory, the film goes on.** When a stick runs out, Android ends the process that draws Sofa's pages, and that
  ended the whole app. Now the film goes on, and the page opens again after it. The player also keeps less of a film
  ahead in memory on a small stick: a third of what Android gives the app.
- **A paused film lets the TV rest:** the screen saver may come on. It couldn't while the player was open.
- **Sofa is looked for until it's found.** On a TV switched on before its network was up, one half of the search ended at
  the first error, for good.
- **The app wears Street**, the look Sofa opens in: black, pink and yellow, on the start page, over the picture, and in the
  app's icon and banner on the TV's home screen (the banner is sharper too). It was still in Midnight's navy and gold.
  The app's own screens stay in Street when a person picks another theme for Sofa's pages.
- **OK on Skip Intro skips the intro.** It opened the player's controls instead, and the film played on.
- **The highlight shows on every control.** Skip Intro is white with a pink line only when OK would press it, dark
  when not; the player's buttons and its time bar get a ring, white and pink, to be seen over any film; on the start page
  a line goes all round what's picked, Connect too, whose highlight was its own colour. The controls and the times keep
  off the edge of the screen, and Skip Intro off the time bar. The two skip buttons say 10 and 30 seconds, as the
  remote's keys do (they were 5 and 15).
- **The start page's small words can be read from the sofa:** the address of a Sofa it found, the example address and the
  lines round the fields were too dark (3.7, 3.8 and 1.5 to 1; now 6.5, 6.5 and 4.2). Its spinner stands still on a TV
  set to remove animations, and a TV that reads its screen out reads its problems and the channel's name.
- Pressing Sofa's icon on the home screen with a film open tells the page where the film was, so Resume is right.
- **Tests:** the emulator check has a TV station of its own (`tv_air.py`). It tries the channels, one that's only on the
  second list, one that isn't available, quick skips, another app in front, Home, and the pages' process ended under a
  film; it then changes channels again and again and compares the app's memory, threads and open files before and after.
  The screen saver and the search on a network that comes up late are not in it.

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
