# AGENTS.md: BariStore (main: a-Shell)

## Goal

BariStore (an app store for iPhone/iPad that signs and installs apps with a
free Apple ID, one device, no computer) for **a-Shell** (holzschu/a-shell, App
Store). **main is the a-Shell build since 1.3.0** (owner, 2026-12-01:
"rootshell 1.0.18 sürümü ile WASM ve multicast'i kaldırdığı için ... ana sürüm
a-shell olacak", "Her şey a-shell üzerine olacak"): the `ashell` branch's
1.2.4-alpha.6, stable enough, became 1.3.0 here (the owner deletes `ashell`).
How it works: `docs/how-it-works.md`; pairing: `docs/pairing.md`; Shortcuts:
`docs/shortcut.md`; switching from the old platforms: `docs/switching.md`.

The other platforms (owner, 2026-12-01: "rootshell ve open minis artık
indirilemesin, ancak hala bu platformlardan birini kullanan güncelleme
alabilmeli"):

- **rootshell**: branch `rootshell` (main's history up to 1.2.3, then
  **1.2.4**, its last build). Rust, wasm32-wasip1; its design notes are its
  AGENTS.md (`git show rootshell:AGENTS.md`: behaviour ported, not code to
  run here). Its builds update from the newest release with a
  `baristore.wasm` (v1.2.4).
- **Open Minis**: branch `minis` (1.0.0–1.1.2, then **1.1.3**, its last
  build). Its builds update from `releases/latest/download/baristore-aarch64`,
  so every release made after v1.1.3 carries 1.1.3's `baristore-aarch64` and
  `.sha256` (main's and rootshell's CI copy them from v1.1.3).
- Neither can be installed any more: the website's install line installs in
  a-Shell only and says where BariStore went anywhere else
  (`docs/install.sh`); their branches' own install scripts say the same.
- 1.1.3 and 1.2.4 change nothing else on their platforms: at every start their
  page says **BariStore works better in a-Shell** (it keeps working; updates,
  fixes, new features and support only in a-Shell, already the best BariStore;
  switching is easy) with **Switch easily**, **Not now** and **Do not show
  again** (`switch_hidden` in their settings.json), and **Options › Switch to
  a-Shell** is always at the top of Options. It explains the switch and its
  safety, has the user choose a password (10+ characters, typed twice), and
  makes one file of everything (their `src/switch.rs`).
- Here, at the bottom of setup's first page, a small **Switching from another
  version?** takes that file (found in a-Shell's folder in Files, picked, or
  pasted) and its password, and the store goes on where the old one was: no
  setup, pairing or sign-in (`switch.py`, below).

## Decisions (owner)

- **Open Minis 1.1.2 is the base for the platform side** (owner, 2026-12-01:
  rootshell's port removed or over-changed things, "reconnecting", "restart
  itself"): the store runs until it is quit, makes its listener again when it
  stops answering, the page shows "Reconnecting…", and after an update it starts
  again into the new build at the same address. **Every fix and feature of main
  1.2.0–1.2.3 that is not rootshell's own is here** (list below).
- **Python** (a-Shell's Python 3.13). Read in holzschu/a-shell (BSD-3,
  2026-11-29): the only runtimes in a-Shell with BSD sockets are Python and
  Node (full a-Shell only, jitless V8); its WebAssembly (`wasm`, `wasm3`,
  `wasmkit`) has no sockets, so main's Rust/wasm program cannot run there; Lua,
  JavaScriptCore and Perl have no sockets or no crypto. Only the standard
  library, `cryptography` and Pillow (both shipped with a-Shell): nothing is
  installed with pip. Pillow is optional (a-Shell mini has none, below).
- **a-Shell or a-Shell mini** (owner, 2026-12-01: "a-shell mini'de de
  çalışıp çalışmadığına bakar mısın? ... çalışıyorsa a-Shell or a-Shell mini
  diyelim. insanlar istediğini indirsin"). Read in holzschu/a-shell
  (2026-12-01): mini (App Store id1543537943, ~400 MB; a-Shell id1473805438,
  2.3 GB) builds the same Swift sources (CommandEnvironment.swift sets
  `TERM_PROGRAM=a-Shell` in both, `APPNAME` a-Shell or a-Shell-mini;
  ExtraCommands.swift's `internalbrowser`, `isForeground`; SceneDelegate's
  web view; the same Execute Command handler) and its commandDictionary has
  `curl`, `tar`, `dash`/`sh`, `ifconfig`, `openurl`, `pbcopy`, `python3`.
  Its Python is python-stdlib + python-mini with the `cryptography`
  bindings, but no Pillow (only full a-Shell embeds `Python-PIL` and
  python-full). Without Pillow (`icons.Image is None`): pictures are kept as
  they are, and the page shrinks one bigger than its size the first time it
  shows it and gives the small copy back (`icons.keep_small`; 1.3.5-alpha.1:
  a source's 1024 px icons and 1290×2796 screenshots, decoded whole, made
  the page lag and the store crash), CgBI icons are made plain (`icons.plain`), and
  the user's icon is checked, sized and written by `png.py` (the page sends
  it as a PNG); signing an app with a custom icon works the same. The page
  and messages name the app as the device does (`ashell.app_name()`, the
  state's `app_name`). README, website and guides say "a-Shell or a-Shell
  mini". Untested on device in a-Shell mini.
- **No audio** (owner, 2026-12-01: "audio kullanmayacağız"), but for JIT
  (below). Only what goes on behind another app needs a-Shell running in the
  background, and a Picture in Picture keeps it running and shows the task:
  pairing (the code; owner: "PiP aynı zamanda kod göndermeye de yarayacak"),
  and, by the same reasoning, Install to LiveContainer of an added IPA
  (LiveContainer downloads it from BariStore). JIT's task ends once its app
  runs (owner, alpha.2: "JIT aktifleştirilsin yeter", as StikDebug); serving
  the app after it, on a device with TXM, keeps a-Shell running with silent
  audio named "BariStore JIT" (owner, 1.3.3-alpha.1: "arka planda BariStore
  JIT adıyla sessiz ses çalıştırarak aktif tutalım (yalnızca gerekliyse)"),
  `awake.py`, only while an app is served. Every other task needs a-Shell in
  front; a stop is noticed and said (`held.py`).
  WebKit pauses the video when a-Shell leaves the front (owner, alpha.1): the
  page plays it again (a muted video needs no tap); when iOS closes the
  Picture in Picture, the task sheet offers to show it again.
- Installed with one line (owner, 2026-12-01):
  `curl -fsSL https://barismd.github.io/BariStore/install.sh | sh`
  (`docs/install.sh`, the website's). The code in `~/Documents/.baristore/app`
  (`$HOME` cannot be written in a-Shell), the command in
  `~/Documents/bin/baristore`; no `cd`, no `exit` in a-Shell, no `python3 -c`
  in the script (§ a-Shell). The script does not start the store (it would
  read the pipe, not the terminal): it says to type `baristore`. It installs
  only where `TERM_PROGRAM` is `a-Shell` (as `ashell.py` tells a-Shell);
  Open Minis's old line (`wget -qO- … | sh`) and rootshell's (`sh -c "$(curl
  …)"`) reach the same address and get a message instead. `baristore update`
  takes main's tarball (`BRANCH`). Builds of the `ashell` branch (1.2.4-alpha)
  update from that branch while it exists; the install line moves them here.
- **The switch file** (`switch.py`; owner, 2026-12-01: everything "şifreli ve
  güvenli bir şekilde bir dosyanın içine", the password chosen by the user,
  every security warning, "sorunsuz çalışacağına kesin emin ol"): UTF-8 JSON
  `{"baristore_switch": 1, "kdf": "pbkdf2-sha256", "iterations": 600000,
  "salt", "nonce", "data"}`, `data` AES-256-GCM (AAD `BariStore switch 1`) of
  a JSON payload `{"from", "version", "made", "files": {name: b64}}` under
  PBKDF2-HMAC-SHA256 of the password (UTF-8; the pages send it in NFC). The
  old builds keep the same files under the same names and formats as this
  one, so they come as they are: account.plist, anisette-*.plist,
  anisette-server, team, signing-key.der, pairing.plist, host-uuid,
  device-port, installed.json (IPA paths made this store's), sources.json,
  defaults-seen, settings.json (known keys only), the user's app icons and
  the cached icons of apps added from an IPA. IPAs stay behind (an app from a
  source downloads its IPA again when it must be signed again; one added
  from a file asks for it then). Nothing is written until the file opened
  and every file this store reads was checked; then this store's own files
  of those kinds (and an enterprise certificate) are replaced and setup is
  done. A file taken from a-Shell's folder is deleted once it worked. A JSON
  file because Safari's and Minis's share sheets and Files take it as it is;
  "Copy it instead" and "Paste it" when no share sheet opens.
- README and website are a-Shell's (owner, 2026-12-01): "About users on
  Minis & rootshell" (docs/switching.md) replaces "About users on Open
  Minis", under the hero's Install button and in README's note; the
  screenshots are the a-Shell page's (Playwright on a running store with the
  real catalog, 390×844 at 2x; the picks and App IDs filled in, as GitHub's
  API and Apple cannot be reached from where they were made).
  The website's Shortcuts (owner, 2026-12-01, after a drop-down menu that
  was "çok saçma": "bu kartlar kaydırılabilsin, yukarıdan da yan yana duran
  butonlardan seçilebilsin"): the four (Home Screen, Refresh all, Refresh by
  itself, Open with JIT) as cards that scroll sideways (swipe, snapping),
  and buttons side by side above them: a button scrolls to its card, a
  swipe moves the button along. Each card: its steps, Open Shortcuts, its
  part of docs/shortcut.md.
- Texts short and plain (owner, 2026-12-01: "sadece ve mantıklı
  açıklamalar"): "a-Shell or a-Shell mini" with their links and
  LocalDevVPN's in the same sentence, nothing about sizes or reading one
  for the other; nothing said twice (README's switching note is only the
  one at the top); README's Use points to docs/shortcut.md; What it does
  says an enterprise certificate signs instead of an Apple ID (owner,
  2026-12-02), as setup offers it; the website too.
- The website and README do not repeat what setup shows (owner, 2026-12-02:
  "Bu zaten içerideki aşamalarda yazıyor ne gerek var"): Install is get the
  apps, paste the line, type `baristore`; Developer Mode, LocalDevVPN, Local
  Network, pairing and sign-in are setup's. The website is plain, interactive
  and whole (owner: "ai durmayan ama interaktif ... sade karmaşık olmayan"):
  a phone whose screens a tab or a swipe changes, four facts, the features as
  one list, the install steps, the Shortcuts cards, safety and questions;
  light and dark, phone to desktop; nothing missed, nothing drowned in text.
- The page's Options › About › Shortcuts is the website's (owner,
  2026-12-02): buttons side by side above cards that scroll sideways.
- Shortcuts that start at once wait for LocalDevVPN (owner, 2026-12-01):
  Refresh all and Open an app with JIT are Connect LocalDevVPN, Wait 3
  seconds, then Execute Command (docs/shortcut.md, the website, the page's
  Options › Shortcuts); the Home Screen one keeps its optional 1 second.
- The pairing code is made when the device sends pair-setup M1 and shown in
  Picture in Picture (a-Shell cannot post notifications) and on the page.
- The Pairing Lab did its job and was removed (owner, 2026-11-30); it is in
  main's history (`94f8072`, `ashell/pairlab/`); the pairing tool that
  followed it (`ashell/pair.py`) up to `4e12d4e`. Its pairing record
  (`~/Documents/BariStore/data/pairing.plist`) is taken over at the first start.
- Commits are the owner's (barismd) with Claude as co-author. Code, comments,
  commits in English; the owner talks Turkish. **No chat links in commits**
  (owner, 2026-12-01: "commite sohbet geçmişinin linki koyulmasın ... bi daha
  da koyulmasın"): a commit message ends with `Co-Authored-By` only, never a
  `Claude-Session:` line. The links were taken out of every earlier commit of
  main, rootshell and minis then (messages only: trees, authors and dates
  the same; new SHAs). The release tags v1.0.1–v1.2.3 stayed on the old
  commits: the session that did it could not push tags; moving them onto
  the new commits is the owner's (one force push of the tags).
- The `test` branch is main plus one commit of its own (owner, 2026-12-02):
  `BRANCH = "test"` and its install line,
  `curl -fsSL https://raw.githubusercontent.com/barismd/BariStore/test/docs/install.sh | sh`,
  so its builds update from it (the owner runs it in a-Shell, the stable
  build in a-Shell mini). Work goes there first; main takes it without that
  commit once the owner says so. Its builds update only when its VERSION
  changes: with the same one, the install line puts a new build in.
- Releases (CI, `.github/workflows/release.yml`): a push to main that
  changes `baristore/` publishes `v<VERSION>` (a stable one as the latest
  release) with 1.1.3's `baristore-aarch64` and `.sha256` from v1.1.3, for
  Open Minis's updates; no `baristore.wasm`, so rootshell's builds stay on
  v1.2.4. a-Shell's builds do not need the releases (they update from the
  branch).
- The page and messages say "device", never "iPhone" (main's rule).
- Device tests come in batches the owner runs; keep their effort low.
- Messages short and plain (owner, 2026-12-01: "kısa ve öz olmalı. Lazımda
  logdan bakar zaten"): what happened and what to do, no explanation in
  parentheses; the log has the rest. A stop with no task cut short says
  nothing. Command answers (`refresh`, `openjit`) are one plain line: a
  Shortcut gets them as its result.
- An empty line in the store's window does nothing (`quit` quits): a
  Shortcut's Execute Command sent one, and the store quit as it started.
  The page's address (`running`) is kept across runs.
- JIT as StikDebug (owner, 1.3.3-alpha.1: "tüm uygulamalar en doğru
  desteklenen şekilde açılmalı stikdebug kadar tutarlı olmalı"; StikDebug's
  Scripts, AutoScriptAssignments.swift, ProcessInfo+TXM.swift, its heartbeat
  and BackgroundAudioManager read 2026-12-03), `device/jit.py`: without TXM
  (StikDebug's rule from ProductType and OSVersion) attach and detach; with
  TXM the app is served until it lets go, as universal.js, legacy.js,
  Geode.js or maciOS.js (`jit.choose`: the user's script, StikDebug's lists,
  LiveContainer and its copies universal (its apps ask through its process),
  else the requests found in the app's code as it was signed,
  `codesign.jit_requests`, or read from its IPA the first time for an app
  1.3.2 signed; else attach only, and universal for an app whose code could
  not be read). Not universal for every app (owner, 1.3.4-alpha.2, asked;
  "bana güvenme çok"): StikDebug runs no script for an app it does not list,
  on TXM an app gets JIT memory only by asking, and an app kept attached for
  nothing has every signal it takes go through the debugger (an emulator's
  fault handlers) and keeps a-Shell awake. Every script answers `brk #0xf00d` and
  `brk #0x69` alike (a legacy app in LiveContainer, ARMSX2 asking universal);
  any other stop goes back to the app. Served on a thread and a tunnel of its
  own, the device's heartbeat answered, a-Shell kept running (`awake.py`). An
  app's script for StikDebug's JavaScript engine (`brk #0x68`, f00d command
  2) is logged, not run: no app is known to send one. A script per app in My
  Apps; `baristore openjit APP [script]` for Shortcuts, which starts the app
  at once (no page, no Picture in Picture).
- My Apps' row is the name, the version and the time left in short ("6 days
  left", one line; days rounded, so a fresh 7-day app says 7); the rest is in
  its •••, with the expiry's date, hour and the days and hours left, and JIT
  as a button by the name at its top (its script stays below) (owner,
  2026-12-02: "No extensions" there, and the time left wrapping, were too
  much). Updates shows the new version, then the one installed ("Now …"):
  "old → new" in one line was cut before the new one.
- A tab's view comes in once, from the side of the tab it comes from, its
  parts one after another; a redraw (a toggle in Options) does not play it
  again (owner, 1.3.1: the screen jumped up and down).
- The page and its sheets are drawn by changing only what differs
  (`morph`; owner, 1.3.4-alpha.3: a tap on an option, even on the install
  sheet, brought every icon back with its spinner and fade, as innerHTML
  made every node again on every redraw: a tap, a toggle, a poll that
  changed the state, a search, the IPA's extensions counted). A node that
  stays keeps its picture, scroll and focus, a field what was typed in it,
  and a switch or a choice moves with its transition (they were made anew:
  no animation was seen). A picture shown once is drawn shown; one that
  failed is not asked for again for two minutes.
- The tab bar's lens can be held and slid to another tab; sheets slide out
  as they slid in (owner, alpha.2). The lens only translates, on a layer of
  its own; its look grows on a layer inside it (a scale on it scaled its
  slide: it overran the bar's right end, alpha.3), measured once per slide.
  Each frame it closes on the finger by a part of the way, its look
  stretching with its speed, and lands with a squash; a redraw while it is
  slid leaves it alone (owner, 1.3.4-alpha.3: it still stuttered; a poll's
  redraw put it back under its tab for a frame).
- Every press is felt (owner, 1.3.4-alpha.3: toggles, presses and zooms
  were not felt): what can be tapped sinks while held and springs back with
  a bounce, a quick tap too (`.press`, kept at least 120 ms); a switch's
  knob springs across, a choice's dot pops, a sheet rises from the bottom
  edge over a dim that fades on its own, and glides to a new height when
  its content changes; a toast pops in and out. Reduce Motion makes all of
  it instant. A sheet's own pages keep its height (owner, 1.3.5-alpha.1: a
  source of one app was very slow, Team Picks was not: the blurred sheet
  glided 808→291→808 px at every step between Sources and a short source).
- Pairing and Install to LiveContainer, which wait for another app, have
  Cancel (owner, alpha.3: Pair again tapped by mistake could not be left).
- LiveContainer2 and LiveContainer3 are in the store (owner, alpha.4:
  LiveContainer offers its copies only when SideStore or AltStore installed
  it, and hands them to their URL schemes, which a-Shell cannot answer). They
  are LiveContainer.ipa made into the copy at signing time as LiveContainer's
  LCUtils.m archiveIPAWithBundleName does (`bundle.livecontainer_copy`:
  com.kdt.LiveContainerN, its own URL scheme, renamed executable with a new
  Mach-O UUID, the grey icon, PrimaryLiveContainerTeamId, no PlugIns, SideStore
  frameworks or intents), with the installed LiveContainer's app group;
  `Options.copy` keeps it for updates and refreshes.
- **The apps in LiveContainer** (owner, 2026-12-05, a user's comment asked
  for them with their versions and updates however they were installed, as
  LBox shows them; for each source browsed, the sources exported as JSON, a
  download folder, deleting IPAs, the folder LiveContainers share): when the
  device's apps are listed and a LiveContainer is among them (any tool's, its
  copies too), its Documents/Applications is read through house_arrest's
  VendDocuments and AFC (`install.livecontainer_apps`), each app as
  LiveContainer names it (LCAppInfo.plist's LCOrignalBundleIdentifier under
  doUseLCBundleId, or its older keys in Info.plist), hidden ones left out.
  My Apps lists them under In LiveContainer. One is the catalog's app with
  its identifier when that is clear (the only one, else the only one of its
  name, else of its version: a tweak keeps the original's identifier;
  `app.same_app`): it opens there ("In LiveContainer 1.2", VIEW), and its
  newer stable version is Update in LiveContainer (My Apps, Updates, its
  sheet), which is Install to LiveContainer: LiveContainer asks to replace
  the app and keeps its data. Only for LiveContainer itself: its copies
  answer livecontainer2:// and 3://, and an install goes to LiveContainer's.
  Shown only while a LiveContainer is on the device: the page lists the
  device's apps again when it comes back to the front with them shown (an
  app updated there, LiveContainer deleted from the Home Screen: they go),
  and a read that fails is logged, not shown.
  Not done: the apps LiveContainer shares between its copies are in its App
  Group, which no other team's app, nor Files or house_arrest, can reach (the
  page says they are not seen); sources are browsed one by one since 1.3.4;
  the JSON export left out (owner: not needed); BariStore keeps no download
  folder, and Options' Clear stored IPAs deletes its IPAs.
- An enterprise certificate (.p12 + .mobileprovision) can sign instead of an
  Apple ID (owner, 2026-12-01), `enterprise.py`. Apps keep BariStore's
  identifiers (under its prefix for a `TEAM.prefix.*` profile); a profile
  for one App ID signs every app with that App ID's application-identifier,
  each under its own identifier, as Feather and zsign do (1.3.3-alpha.1;
  1.3.2 gave every app the App ID itself, so each replaced the last),
  extensions included: zsign signs every bundle with the one profile and
  Feather keeps them (1.3.2 and alpha.1 removed them on an assumption; owner
  asked if that was certain, 1.3.3). An app signed by another team is installed anew beside its old
  copy (iOS refuses an upgrade whose application-identifier changes).
- The page looks like iOS 26 (Liquid Glass) but stays light: blur only on
  what floats (tab bar, sheets, toast); OLED black option. The logo is
  `logo.png` (rendered from `logo.svg`, which stays as its source).
  glisse (0kzh/glisse, owner, 1.3.4-alpha.2: "mantıklıysa yap") is React,
  and its refraction is Chromium's alone (an SVG filter in backdrop-filter);
  in WebKit it draws blur and a lit rim, and a moving filtered lens costs a
  frame's time. So its look is borrowed, not the library: the lit rim on
  what floats, a highlight on the lens; with what it lacked (owner: "eksik
  animasyonlar geçişler"): a sheet's own pages (Sources › a source › an app,
  Reuse an App ID) slide in from the side and back, a choice fills, a
  switch's knob stretches while held, and every press shows (above).
- **Use main profile** (owner, 2026-12-04, issues 26, 27, 28: "Keep App
  Extensions (Use Main Profile)", on by default, in Options and on the
  install sheet, with reused App IDs too): SideStore's PRs 1012 and 1013 and
  AltSign (2025-06) read; LiveContainer's own guide installs
  LiveContainer+SideStore so. Only the app's App ID and profile are asked
  for; each extension keeps its identifier under the app's (the reused or
  custom App ID's too) and is signed with the app's profile and its
  application-identifier (Increased Memory Limit stays the app's); the quick
  refresh renews that one profile. Installed apps keep how they were signed
  (`Options.main_profile`; apps from before have an App ID for each), a
  Replace takes its copy's, and "Extensions too" is not offered with it. When
  iOS refuses such an app for its signature, entitlements, identifiers,
  profile or extensions, the user picks: an App ID for each extension (how
  many more), without extensions, or Cancel (no page: Cancel); the next try
  keeps the refused one's App ID and identifiers. Not for an enterprise
  certificate, whose one profile signs every bundle already.
- The install sheet's App ID (owner, 1.3.4-alpha.2: a Reuse row for each App
  ID took too much room): its own or a new App ID, Replace, one **Reuse an
  App ID ›** row (the one picked shows in it), Custom App ID. Its list names
  the App IDs of apps not on this device, each with what it is under (as My
  Apps tags it: "under …", "extension"), its identifier, and until when on
  the right. New App ID is what `install.fresh_identifier` takes (its own
  identifier, or …2, …3 when an app on the device is under it); when an App
  ID with that identifier is left (a copy installed and deleted before), it
  is offered as its own instead, and an app's own App IDs (…, …2, …3 and
  their extensions') are not in its Reuse list (owner, 1.3.4-alpha.3:
  LiveContainer, on the device, offered New App ID and Reuse LiveContainer,
  its earlier copy's App ID, which New App ID would have taken).
- Only an IPA's Payload/ is signed and sent (1.3.4-alpha.2), as AltStore,
  SideStore and iloader send it: an App Store IPA's iTunesMetadata.plist,
  SwiftSupport/ and Symbols/ are for Apple's store.
- **Languages** (owner, 2026-12-04: English, Spanish, Portuguese, Turkish,
  Chinese, Arabic, Japanese, Russian, French, "hem sitede hem uygulamada",
  right, in place and consistent, nothing translated that need not be): the
  page's texts in `baristore/lang/<code>.json`, keyed by the English text:
  `t()`, `plural()` (each language's plural forms) and `tr()` for what the
  store says (the whole text, else a key with {0}…, else sentence by
  sentence; what has no key, as a technical cause, stays English). The
  device's language (CoreFoundation's list, `ashell.languages()`, then the
  web view's) unless one is chosen on setup's first page or in Options
  (`language`). The website's in `docs/lang/<code>.json` (`data-t`,
  `data-ta`), chosen in its menu or the browser's. Each language uses iOS's
  own words (TR aygıt, eşle, Kestirmeler, araç takımı; RU «Быстрые
  команды»; JA App, デバイス; ZH App, 拷贝, 还原); names (BariStore, a-Shell,
  LocalDevVPN, LiveContainer, App ID, the JIT scripts, a source's tracks as
  it names them, "Nightly" too: owner, 1.3.4-alpha.2, "gecelik"), commands
  and what other apps show in English (Execute Command, Open the app,
  Connect LocalDevVPN, the old builds' Switch to a-Shell) stay English.
  Arabic right to left; a tag or an identifier there takes its own
  direction, and chevrons point the other way. Anisette: Automatic or Manual.
  What goes to the device or into BariStore is "Sending", never "Uploading"
  (owner, 2026-12-05: nothing goes to a server). `tests/test_lang.py` checks every catalog against the page and
  the website. Pull request 24 (a contributor's languages for the page) was
  compared text by text: its better wording is in; its loading (a list from
  the server, an en.json) and words iOS does not use were left.
- **Options › Help** (owner, 2026-12-04): Report a problem, Request or
  suggestion, Log. A report opens a new GitHub issue in the browser, for the
  user to check and submit (`doctor.issue`: titled "[Bug]" or "[Feature
  Request]" as issue 22 was, BariStore's version, the app, the device's model
  and iOS, the log in a <details>; the Apple ID, its owner's and team's names
  and the device's name taken out; the log's oldest lines left out to fit
  GitHub's link, and the whole report copied then). Send logs is a toggle, on
  at first; off, sending offers to turn it on and goes on without it too.
- **Sources** (owner, 2026-12-04): a source is tapped to see its own apps.
  ARMSX2, Nuvio, Nuvio Enhanced and Stremio joined the defaults (the
  addresses their READMEs and site give; Stremio's own source is for AltStore
  PAL, Apple's encrypted packages, so gorlev's, which serves Stremio's IPA
  from dl.strem.io). One source is never listed twice: addresses are
  compared as files (`store.address`: http or https, www., the case of a host
  or of a GitHub owner and repository, GitHub's raw, blob and refs/heads
  forms), one AltSource `identifier` is one source (a second address is kept
  in its `also`), a default joins only when the list has it under no
  address, and adding one the list has says so. A source's apps come 30 at
  a time as it is scrolled, as Featured's (1.3.5-alpha.1, a user: a big
  source lagged and crashed the store; 795 rows drawn at once took 1.26 s
  and 300 ms a frame).

## From rootshell's 1.2.x (ported) and what stayed rootshell's

Ported (not in Open Minis 1.1.2): the second factor's ways (each trusted number
texted or called, the devices, again; a 412 naming the number Apple has;
-22979/-22981 keep the last code; a refusal before any choice is NoCode so the
other client is tried; an Apple ID with nowhere to send a code is NoCode at
once); `au=repair` is signed in (an Apple ID without a second factor; it wins
over hsc 409); the current-Mac client claim and the advertised one, Android
anisette servers refused, anisette servers chosen and added in Options; the
Shortcuts (`baristore`, `baristore refresh`, here a-Shell's Execute Command);
`baristore refresh` in the terminal or in the running store; why iOS stopped
the store, said once on the page, in the log and in a task that failed
meanwhile; Local Network asked before the first pairing; Wi-Fi checked at
every connection (1.2.0 kept the start's answer); no knocking on every port on
mobile data or with LocalDevVPN off (1.2.0/1.2.1); certificate export/import
(.p12) and the certificate list; LiveContainer's certificate, its sources and
Install to LiveContainer (from a source, and of an added IPA); custom App IDs
and reusing one; app icons the user picks; Increased Memory Limit; beta tracks
and updates; one task at a time (here a busy store says so).

Left out as rootshell's own: its WebAssembly runtime and everything built for
it (the async runtime, knocking on its own port before accept, 64 KB answer
slots), Location Diary Mode, quitting after 3 idle minutes and the ⏻ button,
OSC links and notifications, `.rootshellrc`, `ifconfig.txt`, rootshell's
Bonjour lookup for the RemotePairing port (here: the port found last time,
49152, the port mDNSResponder gives for `_remotepairing._tcp` asked by unicast,
then every dynamic port, on Wi-Fi only), releases with a SHA-256 for updates
(here: the branch's tarball, its version and every file checked), "open the
store again after an update" (here it starts again by itself, as on Minis).

## Pairing (device-proven, owner's iPhone 14, iOS 27.2.1, 2026-11-30)

`docs/pairing.md` explains all of it with the code; read it before touching
`baristore/pairing/`. In short: a-Shell has no multicast entitlement, so a
DNS-SD announcement of `_remotepairing-pairable-host._tcp` is sent as a unicast
datagram to port 5353 of this device's own Wi-Fi IPv4 address, to the Wi-Fi
subnet's broadcast address and to the Wi-Fi interface's own IPv6 addresses (every one of the
twelve variants paired at full speed); mDNSResponder takes it only while its
own question is open, so it is sent every second while Settings' Developer Mode
page is shown; a new host identity per pairing, TTL 120 s, goodbyes at the
end and for leftovers at the next start. In the proven tries a silent looping
sound and a Picture in Picture kept a-Shell running behind Settings; this build
uses the Picture in Picture alone (requested on the paused video before
`play()`, never a `play()` outside a tap: an iPhone opens the full-screen
player otherwise). Loopback (127.0.0.1, ::1, fe80::1%lo0) is listed but cannot
be tapped; LocalDevVPN, cellular, multicast, the limited broadcast, raw IP and
DNSServiceRegister do not work (pairing.md § 4). LocalDevVPN was on in every
successful try; pairing without it is untested.

## a-Shell (facts we rely on)

- Entitlements (a-Shell.entitlements, Info.plist): no
  `com.apple.developer.networking.multicast`, no NSBonjourServices; it has
  NSLocalNetworkUsageDescription, UIBackgroundModes audio, fetch,
  remote-notification, and sets AVAudioSession `.playback` at launch. No
  notification API for scripts.
- `sh` without `-c` is dash (a piped script runs); `sh -c` is ios_system's toy
  `sh` (no `$(…)`). ios_system joins a command's arguments and splits them
  again (`ios_execv`): no multi-line `python3 -c`. `tar` is bsdtar.
- `$HOME` is the app container and read-only; Documents (the terminal's start),
  Library and tmp are writable. `~/Documents/bin` is on PATH, and a file there
  starting with `#!/usr/bin/env python3` runs through Python (ios_system reads
  the first line).
- A script piped to `sh` runs in the terminal's own shell: a `cd` in it leaves
  the prompt there (owner, 2026-11-30).
- a-Shell's web view drops requests it no longer needs (a poll cut short when
  a-Shell goes to the background); Python's `http.server` then prints a
  BrokenPipeError traceback in the terminal. Ignore BrokenPipeError and
  ConnectionResetError in the handler's writes and in the server's
  `handle_error` (`web.py`).
- `internalbrowser URL` loads the window's own WKWebView ("a-Shell navigator":
  back, a terminal button that goes back to the terminal and loads its own page
  in that web view, reload, forward). That web view allows every navigation, so
  an app link on the page goes nowhere: other apps are opened with `openurl`
  (`windowScene.open`), run through `subprocess`; `isForeground` says whether
  a-Shell is in front. Its WKWebView sets no `allowsInlineMediaPlayback`: on an
  iPhone a video's `play()` opens the full-screen player; on an iPad it plays
  inline.
- Commands BariStore runs: `ifconfig`, `internalbrowser`, `openurl`,
  `isForeground`, `pbcopy` (all through `subprocess.run(..., capture_output=True)`);
  `TERM_PROGRAM=a-Shell` says BariStore runs in a-Shell. `isForeground` run
  from one of Python's threads finds no window session and answers 0 (in
  front) every time, and iOS leaves a-Shell running for some seconds behind
  another app: so after `openurl` the page's beacon on going hidden is what
  says the app opened (alpha.1 and alpha.3 said LiveContainer did not open
  when it had).
- Shortcuts' Execute Command with "Open the app: No" runs the command in
  a-Shell's extension, stdout and stderr together as the Shortcut's result
  (Refresh all ran so on the owner's device); a command started from a
  Shortcut begins in the App Group folder (BariStore moves to Documents).
- `shutil.rmtree` is not used, nor `tempfile.TemporaryDirectory` (its
  clean-up is rmtree): in the running store (other threads) it hung the
  whole process on the device, in Clear cache (alpha.1) and in the page's
  update, which compiled into one (alpha.4/5; `baristore update`, alone,
  went through). `state.remove_tree` deletes name by name; the update
  compiles the new build in memory.
- `/var` is a link to `/private/var`: the command's path and `$HOME` name the
  same folder each their way, so paths are compared resolved (alpha.1 and
  alpha.2 could not update themselves from the page: "BariStore runs from
  /var/mobile/…, not from its install"; the install line updates them).
- Shortcuts' Execute Command with "Open the app: Yes" opens a-Shell. That
  a-Shell opens another window when a command already runs is wrong (owner,
  2026-12-02): nothing says so.
- Python 3.13 with every socket option, threads, `http.server`, `ssl`,
  `ctypes`; `cryptography` 3.4.8 built without Rust (only its OpenSSL
  bindings: no API newer than 3.4) and Pillow. Two Python interpreters can run
  at once; a command's modules may stay loaded between runs (the launcher lets
  them go before it imports).
- Sockets: UDP to own addresses and the subnet broadcast go; multicast and
  255.255.255.255 send fail with EHOSTUNREACH; multicast receive works (bind
  5353 with SO_REUSEPORT, join the group); raw IP EPERM; DNSServiceRegister
  through ctypes NoAuth. LocalDevVPN (a utun with 10.7.x; utun3 with 10.7.1.1
  there) reflects UDP and TCP sent to 10.7.0.1:P back to port P; the device's
  RemotePairing service answers at 10.7.0.1:49152 (not at its Wi-Fi address or
  127.0.0.1) with `allowsPairSetup: false`, so a host cannot dial and pair: the
  device must tap. That reflection makes a TCP connect to 10.7.0.1:P from our
  own port P (or two of ours, each on the other's port) connect to itself: a
  knock only counts the device's answer to the handshake (1.3.3-alpha.1).
- iOS gives RemotePairing the first free dynamic port at boot (usually 49152;
  a restart gives it back) and answers only a few hundred connections to
  closed ports a second: the search (`session._sweep`) opens connections
  without waiting for each, at most 250 a second, and tries the silent ones
  again slower.

## Layout

`baristore/` the package (version in `__init__.py`): `command.py` (the
`baristore` command, copied to `~/Documents/bin`), `launcher.py` (runs it again
into a new build), `main.py` (the commands, the window), `app.py` (the store's
state and tasks), `web.py` (the page's server, shares), `page.html` (the page,
its Picture in Picture), `ashell.py` (a-Shell's commands), `held.py` (iOS
stopping a-Shell), `awake.py` (silent audio while JIT is served), `update.py`, `store.py`, `install.py`, `icons.py`,
`doctor.py`, `state.py`, `log.py`, `http.py`, `der.py`, `crypto.py`, `srp.py`;
`apple/` (anisette, GrandSlam, developer portal); `sign/` (code signature,
bundles, zip, PKCS#12); `device/` (RemotePairing, TLS-PSK, TCP, RemoteXPC,
session, services, JIT); `pairing/` (the pairable host, its ways, the Pair
flow); `switch.py` (a switch file from Open Minis or rootshell); `png.py`
(PNGs without Pillow, for a-Shell mini); `lang/` (the page's languages);
`certs/`, `logo.svg`. `tests/` (Linux), `tests/peers/` (the Rust peers). `docs/`: the
website (`index.html`, `logo.png`, `screens/`, `lang/` its languages,
`install.sh` the install line's script) and the guides. `.github/workflows/release.yml`: tests, then
the release.

## Rules

- Every test passes on Linux, with a-Shell's `cryptography` 3.4.8 too:
  `for t in tests/test_*.py; do python3 -I "$t"; done`. With `ORACLE=<binary>`
  SRP, SipHash and OPACK are checked against the Rust build's code: copy them, then
  build `tests/peers/oracle`:
  `mkdir -p tests/peers/oracle/main-src && for f in srp.rs siphash.rs pairing/opack.rs; do git show rootshell:src/$f > tests/peers/oracle/main-src/$(basename $f); done && (cd tests/peers/oracle && cargo build --release)`.
  `SMOLPEER=<binary>` (`tests/peers/smolpeer`, `cargo build --release`) runs
  the TCP stack against smoltcp; `BARISTORE_RUST=<rootshell's baristore, native>`
  compares signatures page for page. `SWITCH_FILE=<a file 1.2.4 or 1.1.3
  made> SWITCH_PASSWORD=<its password>` opens and checks a real switch file
  (test_switch.py): make one with their store natively (`cargo build`,
  `HOME=<a home> target/debug/baristore`, then the page's Switch to a-Shell or
  `/api/action` `switch_export`). Check the page (every sheet, the Picture
  in Picture faces, Reconnecting…) in Chromium after changing it.
- No dead code, no extra files. Only what a-Shell needs lives on main.
- Never commit secrets, pairing records, keys, profiles or IPAs.
- Bump `VERSION` in `baristore/__init__.py` on every functional change: the
  installed stores update to what main's `__init__.py` says.
- Say "untested on device" until the owner confirms.

## On device

Changed in 1.3.5-alpha.2 (2026-12-05: a user's comment on LiveContainer,
issue 30's user's new log), untested on device:

- The apps in LiveContainer (above); checked on Linux with a fake AFC
  folder, and in Chromium (My Apps, Updates, an app's sheet; English,
  Turkish, Arabic).
- Issue 30 again (pair-verify at 10.7.0.1:49152, then every tunnel port
  times out). LocalDevVPN swaps the addresses of every IPv4 packet whatever
  its port (its PacketTunnelProvider), so the tunnel's SYN goes the way the
  control channel's went, and en0 or en2 does not change that path. The
  user's ifconfig had cellular data (pdp_ip0) and Personal Hotspot
  (bridge100) on; iOS 27's Connectivity Assist is reported to send a VPN's
  traffic over cellular when it races Wi-Fi: a guess, no cause found, so no
  change in the connection. The log now says whether cellular and Personal
  Hotspot are on and which interface reaches the internet (`doctor`'s
  cellular line). To try: Cellular Data and Personal Hotspot off, or
  Airplane Mode with Wi-Fi on (as StikDebug advises).

Changed in 1.3.5-alpha.1 (2026-12-05: issues 29-31, a user's message about
big sources, the owner seeing one-app sources lag), untested on device:

- Issue 31: "this IPA contains a 32-bit binary" for WeChat's
  libsubstrate.dylib, a fat binary with an armv7 slice beside its arm64 one.
  SideStore installs it. Now a fat binary's 32-bit slices are left out (as
  `lipo -remove` does); an IPA with no 64-bit code is still refused.
  Checked with a fat dylib LLVM built.
- The sources' lag: the three causes above (the rows in batches, a sheet's
  pages keeping its height, pictures shrunk without Pillow); checked in
  Chromium.
- Issue 29 (Refresh all from a Shortcut fails, "fetching the App ID takes
  too long", asked for a delay): not reproduced, and nothing in the refresh
  waits on time; each request has its own timeout (20-60 s). The delay asked
  for is the Shortcut's Wait (3 seconds; more if the network is slow), and
  "Open the app: Yes" gives a slow network the time the extension may not
  have. No change; the log of a failed run would show the step.
- Issue 30 (a-Shell mini, iPhone14,5, Wi-Fi on en2: pair-verify ok at
  10.7.0.1:49152 each time, then every tunnel port the device gives times
  out): the tunnel is dialled at the same address as the control channel
  that answered, so the device's listener gets no SYN through LocalDevVPN
  there. Not reproduced; nothing in the code tells it apart from the owner's
  device. No change until more is known (what en2 is, another VPN or filter).

1.3.4 (1.3.4-alpha.1 to alpha.3 on the test branch, then the wording
below) was tried by the owner on their device and released to main as
verified (2026-12-05: "Beğendim", "1.3.4 verified olarak main'e pushla").
What came from other users' devices (the YouTube IPA, en2, the Kravasign
.p12) is as each item says.

Changed in 1.3.4: "Sending", not "Uploading" (owner, 2026-12-05: nothing
goes to a server, the IPA is sent to the device), in every language: an
install's progress, an added IPA sent to BariStore failing or stopping, and
the website's and README's Refresh in seconds.

Changed in 1.3.4-alpha.3 (the owner's notes on alpha.2, 2026-12-04): the
page drawn by changing only what differs, the presses, switches, lens and
sheet motion, and LiveContainer's App ID choices, all above; checked in
Chromium too (the same icon element across taps, no new icon requests; a
switch's knob mid-slide; frames under 17 ms while the lens is slid).

Changed in 1.3.4-alpha.2 (the owner's notes on alpha.1, issues 26-28 and two
users' logs, 2026-12-04):

- Use main profile, the Reuse list, the translations and the page's
  transitions above.
- "install failed: APIInternalError Failed to unarchive journal entry data
  from /var/installd/Library/MobileInstallation/Journal/…" (a user's
  YouTube IPA, a-Shell mini, iPhone18,5, 1.3.3). No report of it anywhere;
  the IPA could not be fetched here (a draft release). BariStore sent every
  file of the IPA, iTunesMetadata.plist of a decrypted App Store IPA too,
  which installd takes in as App Store metadata; the tools that install it
  send Payload/ alone. Now only Payload/: the likeliest cause, not a proven
  one.
- "download incomplete (7027297 of 21218913)" and "(715711 of 720000)" (the
  owner's log on 1.3.3): sources that gave wrong sizes, issue 23, fixed in
  1.3.4-alpha.1 (the servers sent 7027297 and 715711 bytes, whole).
- JIT: an app 1.3.2 signed whose IPA is gone (its code not read) gets
  universal.js instead of attach only.

Changed in 1.3.4-alpha.1 (reports on 1.3.3, 2026-12-04, and issues 22 and
23), each from its cause; the languages, Help and the sources above too:

- "Not on Wi-Fi" on Wi-Fi (a user's iPhone14,5): its Wi-Fi address was on
  en2 and en0 had none; 1.3.3 looked at en0 only. Interface names are not
  API (Apple's developer forums report the same since iOS 16). Now any `en`
  interface with an IPv4 address that is not link-local, the routed one
  first, then en0 (`netinfo._lan`), for the Wi-Fi check, the announcement
  and its IPv6 addresses.
- "This .p12 uses an older encryption BariStore cannot open" (a user's
  Kravasign certificate): 1.3.3 read only PBES2 with AES. Now PKCS#12's own
  encryption too (SHA-1 with Triple DES or RC2, RC2 written here as no
  library a-Shell has offers it) and PBES2 with Triple DES, an empty
  password written either way, the MAC with SHA-1 to SHA-512; checked with
  OpenSSL's `-legacy` files and RFC 2268's vectors.
- Issue 22: a custom or random App ID was still registered with the app's
  name. Now only an app under its own identifier is named; another is named
  as Xcode names its App IDs ("XC com example app", `install.app_id_name`).
- Issue 23: a source that gave a wrong size (160000000 for 143420947 bytes)
  had its IPA refused as "download incomplete". Now a download is whole by
  the server's Content-Length, its SHA-256 if published and the end of its
  zip; a source's size only shows progress. The zip's end record without a
  comment (most IPAs) was looked for three bytes too early and not found,
  so the install sheet could not count an IPA's extensions; found now.
- A source that did not answer brought every source's cached versions of
  its apps back, which could keep a source that answered from adding its
  newer one; now only its own.

Changed in 1.3.3 (reports on 1.3.2, 2026-12-03; 1.3.3-alpha.1 on the test
branch), each from its cause, untested on device:

- An enterprise profile for one App ID installed one app at a time (a user:
  Feather installs many with the same certificate). 1.3.2 gave every app the
  profile's App ID as its CFBundleIdentifier, so each install replaced the
  last; Feather and zsign keep the app's identifier and only take the
  profile's application-identifier. Now so (above). Also: an app signed by
  an Apple ID was signed again with the enterprise certificate under the same
  identifier (`app_id[:-1]` of `*` is "", so every identifier matched), which
  iOS refuses; it is installed anew beside its old copy now.
- "Connecting…" until the device was restarted (a user's log, a-Shell mini,
  iPhone15,4, LocalDevVPN and Wi-Fi on). RemotePairing was not on 49152; the
  search knocked 32 ports at a time for at most 90 s (about a tenth of them),
  took a socket that read its own handshake back through LocalDevVPN for the
  service (port 49943, saved and tried first ever after; it then refused) and
  said "Join Wi-Fi and connect LocalDevVPN", and the page's check and a task
  searched side by side. Now: mDNSResponder asked by unicast, then every
  dynamic port; only the device's answer counts; one search for everyone,
  its progress shown; a port that refuses is forgotten; "Restart the device"
  when nothing answers.
- JIT in LiveContainer and emulators (ARMSX2 crashing with or without JIT;
  ManicEMU, Dolphin, Husk and Provenance seeing JIT but crashing or "JIT not
  enabled" when a game opens; ManicEMU "JIT active but active debugger
  isn't", iPhone 15 Pro Max, iOS 27). On TXM (every device on iOS 27) an app
  asks the debugger for each region as it needs one, a game's included: the
  debugger must stay attached and answer. 1.3.2 served from a-Shell, which
  iOS stops seconds after it leaves the front, so later requests went
  unanswered; ARMSX2's `brk #0xf00d` under legacy.js and a legacy app's `brk
  #0x69` in LiveContainer under universal.js were sent back as SIGTRAP (a
  crash); Provenance and other unlisted apps were only attached. Now: served
  as above, a-Shell kept running with silent audio, the heartbeat answered,
  apps without TXM only attached.
- Icons: one picture that failed was fetched again on every redraw of the
  page (twenty times in a second), and a source's CDN then answered 429 to
  all its icons. Now a failed picture waits (an hour, two minutes when no
  answer) and a host that answered 429 is left alone until its Retry-After.
- The website's phone had an empty band under its screen (owner, on a phone
  and a computer): the phone had the screenshots' shape with its padding
  inside it, so the screen was taller than the picture. The screen has that
  shape now (`docs/index.html`; checked in Chromium, 1920×960 and 390×844).

Fixed in 1.3.2 (a user's report and log on 1.3.1, 2026-12-02: with an
enterprise certificate a second app deleted the first): their profile was for
one App ID (`app.coyote3037.pomegranate5963`), so every app took it and each
install replaced the last one, its data included, without a word. 1.3.2
took that as not fixable for such a profile and asked before an install;
1.3.3 gives each app its own identifier (above). The owner tried the 1.3.2
test build and said it is fine ("ok her şey", 2026-12-02); the enterprise
question itself is untested on device.

Fixed in 1.3.1 (two users' reports on 1.3.0, 2026-12-01: "sending code to
text and getting this error", "BariStore failed: TypeError: 'Headers' object
is not iterable"): `http.Client.request` made a JSON request's headers again
with `Headers(headers)`, which could not go through a Headers: every request
with `json=` and GrandSlam's headers failed, which are the text-message and
call codes only (PUT /auth/verify/phone when Apple asks for a text or the
user picks Text/Call, POST …/securitycode for the code). The tests' fake
Apple had its own put/post and never ran the real client:
test_apple.py's SecondFactorOverHttp now runs the real client and
GrandSlam's headers against a local server playing those endpoints (it
fails on 1.3.0 with that very error).

Untested on device (1.3.0): the switch from Open Minis 1.1.3 and rootshell
1.2.4 (their notice and Switch to a-Shell, the file saved through Safari's or
Minis's share sheet or copied, found in a-Shell's folder, picked or pasted in
a-Shell's web view); the install line refusing in Open Minis and rootshell.
Linux-verified (2026-12-01): a home written by the Rust builds' own writers
(Apple ID session, anisette identity, pairing, host UUID, port, signing key,
three apps with App IDs, a custom icon and an added IPA's icon, sources,
settings, and what must not go), the file made by rootshell's running store
(natively and as WebAssembly in rootshell's worker, the page answering
meanwhile) and by Open Minis's (natively), taken by this store through its
page's route, every file read back by this build's own readers; a wrong
password, a changed file and another file change nothing; all with
`cryptography` 3.4.8 too; the three pages in Playwright (notice, Not now, Do
not show again, Options, the password checks, Save shared or downloaded, Copy
it instead; Switching from another version? with a found, a picked and a
pasted file).

Most of 1.2.4-alpha.2 seen working by the owner ("çoğu şey ok"). Seen working
(1.2.4-alpha.1, their device, iPhone14,5): the
install line, the store in a-Shell's browser, pairing with the Picture in
Picture (play tapped by hand after leaving a-Shell), sign-in, install and
signing (about a second), Refresh all from a Shortcut in the background,
Clear stored IPAs, the running store found again by the Shortcut, LiveContainer
receiving the certificate.

Reported in alpha.2 and changed in alpha.3: the Show Picture in Picture
button stayed while it was shown and went when it closed (now its own
record of being shown, asked every second); back in a-Shell iOS closes the
Picture in Picture; JIT held the Picture in Picture (now served on a thread);
the page could not update itself (paths compared resolved).

Reported in alpha.3 and changed in alpha.4: Pair again could not be
cancelled; the pairing sheet's button came and went as it slid in;
"LiveContainer did not open" after it had; the lens overran the bar's right
end and stuttered while slid.

Untested on device (1.2.4-alpha.6): the page's update (alpha.4 and alpha.5
stopped the store at it); LiveContainer2 and LiveContainer3 (that
LiveContainer sees and uses them); Cancel; the page's beacon deciding that
LiveContainer opened; the lens slid; the Picture in Picture playing on by
itself behind Settings and its Show again button; the lens slid between tabs;
sheets sliding out; the update from the page and the restart into it; JIT
served on a thread with no Picture in Picture (LiveContainer with universal;
Henge, AetherPS4); `baristore openjit`; the enterprise certificate; the
listener made again after a suspension; saving an export when the browser
gives no share sheet.
