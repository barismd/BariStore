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
alabilmeli"; since 1.4.3, owner, 2026-12-11: "Minis ve rootshell için sürüm
yayınlamayı bırakalım. Desteği keselim. Kullanan kullanmaya devam etsin,
branchları siliyorum ikisi için de"): no releases for them any more, their
branches deleted, their code in the tags of their last builds.

- **rootshell**: tag `v1.2.4` (main's history up to 1.2.3, then **1.2.4**,
  its last build). Rust, wasm32-wasip1; its design notes are its AGENTS.md
  (`git show v1.2.4:AGENTS.md`: behaviour ported, not code to run here). Its
  builds update from the newest release with a `baristore.wasm` (v1.2.4).
- **Open Minis**: tag `v1.1.3` (1.0.0–1.1.2, then **1.1.3**, its last
  build). Its builds update from `releases/latest/download/baristore-aarch64`,
  which releases up to v1.4.2 carried (1.1.3's); since 1.4.3 they do not, and
  its builds stay as they are.
- Neither can be installed any more: the website's install line installs in
  a-Shell only and says where BariStore went anywhere else
  (`docs/install.sh`); their own install scripts said the same.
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
  Picture in Picture, the task's square offers to show it again.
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
  Minis"; since 1.4.0-alpha.5 (owner: "Note(about users in minis &
  rootshell)'deki kısmı kaldırıp donate butonu koyalım") Donate stands where
  that note was, under the hero's Install button and at README's top, and
  the switch is one line under Install and a question on the website; the
  screenshots are the a-Shell page's (Playwright on a running store with the
  real catalog, 390×844 at 2x; the picks and App IDs filled in, as GitHub's
  API and Apple cannot be reached from where they were made; a neutral
  account and certificate names, no real person's), shown as the device
  shows them (owner, 1.4.0: "a-shell navigator, dynamic island ve ekran
  kenarlıkları da ekle ... kötü veya kalitesiz durmayacak şekilde"): the
  page at a-Shell's web view's size (390×738) under the status bar with the
  Dynamic Island and a-Shell's navigator, the home indicator over its foot,
  in the device's frame (a black bezel, a titanium rim, the side buttons;
  the website draws that frame in CSS around `docs/screens/`). Since 1.4.0-alpha.4
  (owner: "her özelliğe dikkat çekecek ... readmede mobilde ekranı
  kaplamasınlar", "Önerilen uygulama ppsspp değil livecontainer"): the
  recommended app in them is LiveContainer (its own source added), and
  README shows eight pictures in `docs/readme/`, a feature's caption over
  its screen on navy, four a row at 24% of the width (two short rows on a
  phone, where 200 px each had filled the screen one under another).
  The website shorter (owner, 1.4.0: "Kısa ve her şey göz önünde olsun
  gereksiz ve birden fazla bahsedilen özellikleri vs kaldır"): What's new
  three cards; What it does rows that open to say more ("tıklandığında
  detayı açılan özellikler"); no question that another part answers.
  The website's Shortcuts (owner, 2026-12-01, after a drop-down menu that
  was "çok saçma": "bu kartlar kaydırılabilsin, yukarıdan da yan yana duran
  butonlardan seçilebilsin"): the four (Home Screen, Refresh all, Refresh by
  itself, Open with JIT) as cards that scroll sideways (swipe, snapping),
  and buttons side by side above them: a button scrolls to its card, a
  swipe moves the button along. Each card: its steps, Open Shortcuts, its
  part of docs/shortcut.md.
- Texts short and plain (owner, 2026-12-01: "sadece ve mantıklı
  açıklamalar"): "a-Shell or a-Shell mini" with their links and
  the loopback VPN's in the same sentence, nothing about sizes or reading one
  for the other; nothing said twice (README's switching note is only the
  one under Install); README's Use points to docs/shortcut.md; What it does
  says an enterprise certificate signs instead of an Apple ID (owner,
  2026-12-02), as setup offers it; the website too.
- The website and README do not repeat what setup shows (owner, 2026-12-02:
  "Bu zaten içerideki aşamalarda yazıyor ne gerek var"): Install is get the
  apps, paste the line, type `baristore`; Developer Mode, the loopback VPN,
  Local Network, pairing and sign-in are setup's. The website is plain, interactive
  and whole (owner: "ai durmayan ama interaktif ... sade karmaşık olmayan"):
  a phone whose screens a tab or a swipe changes, four facts, the features as
  one list, the install steps, the Shortcuts cards, safety and questions;
  light and dark, phone to desktop; nothing missed, nothing drowned in text.
  Drawn as the store is (owner, 1.4.0-alpha.3: "bu uygulama tasarımına
  uygun yeni özelliklere dikkat çekecek şekilde"): grey grouped lists, large
  titles, the store's navy and colours, icons in coloured squares as Options
  has them, round cards with no shadow and no blur; What's new (the newest
  features, each with its screen) after the four facts, sideways cards on a
  phone.
- The page's Options › Shortcuts is the website's (owner,
  2026-12-02): buttons side by side above cards that scroll sideways.
- The Shortcuts (docs/shortcut.md, the website, the page's Options ›
  Shortcuts) begin with Connect the loopback VPN, iOS's own **Set VPN**:
  Connect, Clash Mi (the name Clash Mi gives its VPN in Settings › VPN,
  its AppUtils.getName), each language's iOS name for it (owner, 1.4.2:
  Clash Mi's ON/OFF "çalışmıyor. set vpn'e geç"). No Wait after it (owner,
  1.4.2-alpha.2: "Wait 3 seconds'a gerek yok"): Set VPN asks for the
  connection and goes on, and a task asks the loopback again for up to
  5 s (`session.VPN_WAIT`; it was two tries, about 2 s). Refresh all is then Execute Long Command
  `baristore refresh` and Show Notification; Open an app with JIT and the
  Home Screen one Execute Command with Open the app: Yes (the Home Screen
  one's VPN step optional).
- **A loopback VPN**, not LocalDevVPN (owner, 1.4.0-alpha.5: LocalDevVPN is
  no longer in the App Store; Karing's loopback did not connect; "her
  yerde" loopback VPN): any VPN that hands what is sent to 10.7.0.1 back to
  the device will do (§ a-Shell). The website offers **Clash Mi** (KaringX,
  App Store id6744321968, open source, the mihomo core; owner, 1.4.2-alpha.2:
  "clash mi kullanalım. eğer url sheme ile tek tıkla ekleme varsa") with
  BariStore's profile, `docs/loopback.yaml` (mihomo's `tun.loopback-address:
  [10.7.0.1]`, which hands back TCP alone, and no proxy: `MATCH,DIRECT`,
  `proxies: []`, as Clash Mi refuses a profile whose text has neither
  `proxies` nor `proxy-providers` (its ProfileManager.validFileContentFormat,
  a search of the text; owner, alpha.2: "Invalid Clash Yaml file: proxies
  and proxy-providers not found"); no `route-address`, as Clash Mi answers DNS with fake IPs from its own tunnel's
  range, which must be routed into it too), added in one tap with Clash Mi's
  own link (`clashmi://install-config?url=…&name=BariStore`, its
  SchemeHandler: its Add Profile with ours, chosen when it is the first
  profile); setup's VPN step (No loopback VPN? Set one up) and Options ›
  Loopback VPN (under Install options; owner, 1.4.0) show the same, the
  store's link from the branch it updates from. That LocalDevVPN, or another
  loopback VPN the user already has, works too is one sentence there, on the
  website and in README; no other app is named (owner, 1.4.0: "uzun bir
  açıklama yapmak yerine ... onların da çalışacağını söylememiz yeterli").
  The profile's link to paste in Clash Mi (Add Profile Link, with Copy) and
  that sentence are under **Add manually ›**, closed, on the website, the
  page's Loopback VPN and README (owner, 1.4.1: "Her yerde bu şekilde olsun
  bu menü"); the page's is the store's own link, the one its Add sends. mihomo (its Alpha branch, 2026-12-11) passes the profile's test
  (`-t`) and refuses a wrong loopback address; users ran Clash Mi so for
  SideStore (a profile or Clash Mi's Overwrite with that line: LiveContainer
  issue 1478, tom-snow/Sidestore-ClashMi); a Poki user's Clash Mi did not
  reach the device after a restart until LocalDevVPN had once (Poki issue
  528). Clash Mi with this profile reaches the device (owner, 1.4.2-alpha.3:
  "Her şey tamam"). Untested on device: Karing, any other VPN.
  Clash (Clash - Rule Based Proxy), BariStore's VPN in 1.4.0 and 1.4.1 with
  a Surge module (`[IP Rewrite] 10.7.0.1 = reflect`; on device, owner,
  2026-12-10), took its loopback away on iOS (its Telegram channel,
  2026-12-11: "也将在今天内删除iOS版本内置的本地回环的功能"; TestFlight
  1.0.21 (247): "不再支持本机回环：配置里的回环设置会被直接忽略，不报错";
  issue 49). As Apple took LocalDevVPN off the App Store, sing-box MT left
  it until it could "push an update limiting their functionality" and
  rejects `tun.loopback_address` in App Store builds since 1.14.9 (its
  changelog). Karing and Clash Mi still have one, no removal announced
  (their issues read 2026-12-11).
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
  release), with no file (since 1.4.3: no `baristore-aarch64` for Open Minis,
  no `baristore.wasm` for rootshell, above). a-Shell's builds do not need the
  releases (they update from the branch).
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
- A Shortcut's task (`refresh`, `openjit`) goes to the running store only
  while its page is in front (`main.task_store`, `Web.front`: the page
  asked for the state while shown in the last 3 s and did not go hidden
  since) or it runs in the command's own process (a-Shell itself runs the
  command, as Execute Long Command does: the store runs while the command
  does); otherwise the command does it itself, as with no store running,
  and a store busy with a task says so (owner, 1.4.1: with a-Shell mini
  left in the app switcher, Refresh all said "İşlemin tamamlanması çok
  uzun sürdü" with Execute Command and Execute Long Command alike, and the
  store said it refreshed once a-Shell was opened again: the store took
  the task, iOS stopped a-Shell behind Shortcuts, and the command waited
  for it). A store iOS stopped answers nothing: it is asked for 1.5 s; one
  in front that stops answering is waited for 4 times 4 s, not 10 times 8.
  A command a Shortcut ran reports its progress to Execute Long Command
  (`main.Progress`, a-Shell's `progress`) once a second from its own
  thread: the task's step and a count that only grows.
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
- **Options › JIT scripts** (owner, 1.4.0-alpha.3: "mümkün ise .js import
  edilebilsin stikdebugdki gibi"): a .js imported there (512 KB at most,
  kept by name in `jit-scripts/`, `js:NAME` as a script's id) runs as
  StikDebug's RunJSView runs it (read 2026-12-09): JavaScriptCore's C API
  through ctypes (iOS's own framework; libjavascriptcoregtk on Linux for the
  tests), the same functions (`get_pid`, `send_command` answering the
  debugger's reply, `prepare_memory_region` "OK", `hasTXM`, `resume_app`,
  `log`), the script attaching by itself. A resume waits for the app as
  long as it runs, any other command 30 s; once the app quits a script that
  goes on is stopped (JavaScriptCore's time limit) and an app left attached
  is let go (`device/jsjit.py`). Where JavaScriptCore cannot call back into
  Python, universal.js serves instead (logged). Chosen for any app, in its
  JIT script, beside the built-in four; deleted, its apps go back to
  Automatic. The page checks a file is JavaScript before it sends it.
- **My Apps › In LiveContainer** (owner, 1.4.0-alpha.3: LiveContainer's
  apps, their versions and updates; JIT in one tap without going through
  LiveContainer's "waiting for JIT"; a script per app; `baristore openjit lc
  bundleid` in Shortcuts; its shared apps only if reading them is proven,
  else said in small type): `lcapps.py` reads LiveContainer's own Documents
  through house_arrest as LiveContainer lists them (LiveContainer's
  LCAppInfo.m and its SwiftUI app list, read 2026-12-09): each
  `Applications/*.app`, its Info.plist and LCAppInfo.plist (the identifier
  LiveContainer shows, `LCOrignalBundleIdentifier` when it changed it), its
  icon (owner, 1.4.0-alpha.5: it looked poor; LCAppIconLight.png is
  IconServices' Home Screen picture, 60 pt masked): a source's for the same
  identifier, else the app's own widest icon file (`bundle.icon_files`),
  else LiveContainer's; hidden and locked apps left out (Face ID
  guards them there). The apps it shares with LiveContainer2 and 3 are in
  its app group, which house_arrest does not open: not shown, and the page
  says so under the list. Kept as last read (`lc-apps.json`, `lc-icons/`),
  read again each time the page opens; an update is the newest stable
  version a source offers for the identifier, sent through LiveContainer's
  own install (Install to LiveContainer). JIT: LiveContainer launched under
  the debugger with `-selected FOLDER` (LiveContainerMain reads `selected`
  from NSUserDefaults, whose argument domain comes first), served with the
  app's script: the user's (`lc:` and its identifier in `jit_scripts`), else
  the one LiveContainer keeps for it (`jitLaunchScriptJs`, run as an
  imported script, on TXM), else universal. An app never run there has no
  data container, and LiveContainer's launch then fails with "Container not
  found" (owner, alpha.5: ARMSX2 installed and opened with JIT at once):
  `lcapps.give_container` makes one first as LiveContainer's runApp does
  (`Data/Application/<UUID>/LCContainerInfo.plist`, `LCContainers` and
  `LCDataUUID` in its LCAppInfo.plist). Open opens it without JIT
  (`livecontainer://livecontainer-launch?bundle-name=`). While it is read,
  the list says so with a spinner, in a row over the apps last read or in
  its empty card, and nowhere else (owner, 1.4.3: it said so above the list
  too). An app with an update shows the new version, "Now …" under it, and
  a circular arrow beside JIT that updates it (owner, 1.4.3: "Update" in
  words left "Update: 3…" of the version); the versions wrap, never cut. An
  app's page has the head of an app's page in Featured (owner, 1.4.3: its
  buttons were not under its name, nor centred): the icon beside its name
  and version, Open with JIT wide under them, Open small with
  LiveContainer's icon, Update in words in its card below.
- My Apps (owner, 1.4.0-alpha.5): its apps' card begins with a thin
  Refresh all row and ends with a thin In LiveContainer row (LiveContainer's
  icon, the number of updates), App IDs a card of its own; the foot says
  only "Touch and hold an app for more." In LiveContainer's foot says only
  that shared and locked apps are not shown. The updates banner above it
  has its glyph and chevron in the rows' columns (owner, 1.4.1:
  "Simetrik değiller") and no count of its own, which its words say
  (owner, 1.4.3: "sayı solda da yazıyor zaten").
- My Apps' row is the icon in its ring, the name, the version and the time
  left in short ("6 days left", one line; days rounded, so a fresh 7-day app
  says 7) (owner, 2026-12-02: "No extensions" there, and the time left
  wrapping, were too much). The ring has the icon's own shape, a little
  outside it, and empties clockwise from the top (owner, 1.4.0: "yuvarlak
  yapmayıp default ios uygulama ikonu kenarları ölçüsünde biraz dıştan";
  `ringIcon`): a free team's apps on 7 days, a paid team's and a
  certificate's on a year. A tap opens the app's page (the expiry's date,
  hour, days and hours left, JIT and its script, what signed it), its head
  as an app's page in Featured has it (owner, 1.4.3: its buttons were not
  where the icon ends, nor centred): the icon in its ring, as large as
  Featured's (140 px), beside its name, version and time left, Refresh wide
  under them and Open with JIT small, ending where the icon ends; a long
  press lifts the row with its menu. Updates shows the new version, then the
  one installed ("Now …"): "old → new" in one line was cut before the new
  one; Update all when there are more than one (1.4.0).
- A tab's view comes in once, rising a little as it fades in; a page opened
  from it slides in from the side and back, as iOS's navigation does, and
  each tab keeps its own pages; a redraw (a toggle in Options) plays nothing
  again (owner, 1.3.1: the screen jumped up and down). The web view's own
  swipe from the edge goes back too, one page at a time down to the tab's
  home and no further, a swipe the other way opens nothing left, and a tab
  tapped (the sidebar's too) opens at its home (owner, 1.4.0-alpha.2 and
  alpha.3: it flickered, showed two tabs over each other, left a white page
  at a tab's root, opened a page closed before, and an iPad's tab kept its
  page): the open tab's pages are the history's entries (0 its home, k its
  k-th page, the screenshot viewer one more), with one guard entry before 0
  that a-Shell's own edge pan needs (it begins only where the web view
  cannot go back, and hides the page). Swiped to, the guard pushes 0 again
  from the home as it is drawn, so its picture is the home; entries ahead
  of a page swiped back from are visited and left at once
  (`settle`), so WebKit's picture of them is the page itself. A swipe
  shows the page as it is (the swipe was the motion), its scroll as it
  was. An iPad's page swipes on its own, its sidebar staying (`paneSwipe`;
  owner, alpha.3: the sidebar moved with it): `touch-action: pan-y` keeps
  WebKit's swipe off the page, and the page under it is drawn beside; the
  swipe from the screen's edge is WebKit's and cannot be held. The pane's
  own edge, beside the sidebar, starts it at once as iPadOS's split views
  do (`#edge`, 30 px under the bar and the 30 px beside the sidebar; owner,
  1.4.0: a swipe from there did nothing on the device). Its touches are
  heard on the document, as the sources' rows' are, which work on the
  device (owner, 1.4.3: still nothing from beside the sidebar): anywhere in
  the pane, its bar and the margins beside the page too; a page under that
  cannot be drawn leaves the background, the swipe goes on; `#edge` is
  hidden while the page moves (Chromium painted the sidebar into it). A page's bar (‹ and the page it goes back to, its
  title once scrolled) is drawn over the page, not in it (`#bar`): in the
  page, WebKit stopped painting it once the page had slid in, though it
  could still be tapped (owner, alpha.1). Its title is centred between ‹
  and what is on the other side and cut before it reaches either (`fitBar`;
  owner, 1.4.1: a source's long name ran over ‹ Sources). Lists that grow (My Apps, a
  source's apps, Featured's, search, news, Updates, App IDs, Reuse, an
  app's versions) show 30 rows, then 30 more as they are scrolled
  (`batched`; owner, alpha.2: "kaydırdıkça yüklenilsin"); pictures load as
  they come near.
- The page and what shows over it are drawn by changing only what differs
  (`morph`; owner, 1.3.4-alpha.3: a tap on an option, even on the install
  sheet, brought every icon back with its spinner and fade, as innerHTML
  made every node again on every redraw: a tap, a toggle, a poll that
  changed the state, a search, the IPA's extensions counted). A node that
  stays keeps its picture, scroll and focus, a field what was typed in it,
  and a switch or a choice moves with its transition (they were made anew:
  no animation was seen). A picture shown once is drawn shown; one that
  failed is not asked for again for two minutes.
- The tab bar floats (owner, 1.4.0: "Tek isteğim 1'in altındaki bar'ın
  yüzen olması"), on a tab's home only: a page opened from it sinks it
  away, and it rises back at the return (owner, alpha.2 and alpha.3); its
  labels fit the lens (10 px). 900 px wide and more (an iPad) a sidebar
  takes its place, with no search of its own (Featured has it; owner,
  alpha.3).
  Its lens can be held and slid to another tab (owner, alpha.2). The lens
  only translates (a scale on it scaled its slide: it overran the bar's right
  end, alpha.3), measured once per slide; each frame it closes on the finger
  by a part of the way; a redraw while it is slid leaves it alone (owner,
  1.3.4-alpha.3: it still stuttered; a poll's redraw put it back under its
  tab for a frame).
- Every press is felt (owner, 1.3.4-alpha.3: toggles, presses and zooms
  were not felt): what can be tapped sinks while held and springs back with
  a bounce, a quick tap too (`.press`, kept at least 120 ms); a switch's
  knob springs across, a choice's dot pops; an alert and the task's square
  pop in over a dim and fade out; a toast drops in and out. Where WebKit
  gives its switch a tap the device feels (iOS 18), a hidden switch is
  toggled for a tab slid to, a long press, Refresh (`haptic`; untested on
  device). Reduce Motion makes all of it instant.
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
- Enterprise certificates (.p12 + .mobileprovision) sign instead of an Apple
  ID (owner, 2026-12-01), named "certificates" on the page, the website and
  README (owner, 1.4.3: "Enterprise certificate yerine certificate diyelim
  (başka türlü sertifikalar da var)"; setup's Use a certificate instead,
  Options › Certificates, Add a certificate), or beside it, several of them (owner, 1.4.0, issue
  41), `enterprise.py`: each in `enterprise/<serial>/` (1.3.x's one is moved
  there). With more than one way to sign, Install asks every time: the Apple
  ID on top (its App IDs left, how many reusable, its apps on the device),
  then each certificate (its team, until when, its apps); one tapped
  installs. An installed app is updated and refreshed with what signed it
  (`App.signer_of`: its certificate while BariStore has it, else the Apple
  ID; one job per signer, `App.jobs`), a refresh of both says each part.
  Use main profile is the Apple ID's. Apps keep BariStore's
  identifiers (under its prefix for a `TEAM.prefix.*` profile); a profile
  for one App ID signs every app with that App ID's application-identifier,
  each under its own identifier, as Feather and zsign do (1.3.3-alpha.1;
  1.3.2 gave every app the App ID itself, so each replaced the last),
  extensions included: zsign signs every bundle with the one profile and
  Feather keeps them (1.3.2 and alpha.1 removed them on an assumption; owner
  asked if that was certain, 1.3.3). An app signed by another team is installed anew beside its old
  copy (iOS refuses an upgrade whose application-identifier changes).
- The page (1.4.0, made anew; owner: plain, light, not AI-looking, familiar
  to a new user, icons, less clutter, an iPad layout, pages instead of
  sheets; of five designs they chose "iOS Klasik") is drawn as iOS draws its
  own apps: grouped lists on grey, large titles, the floating tab bar
  (Featured, My Apps, Options), pages that slide in, alerts in the
  middle, a task as a square with the app's icon in a ring (a task with no
  app, as signing in, a glyph in its ring, as "Reconnecting…" and an IPA
  added have, in the text's colour, no tile: owner, alpha.3; the ring turns
  on at each redraw, one node, one animation: it jumped back at sign-in;
  the percent only in the ring; its
  title says how it ended: "Aidoku installed", "Couldn't install Aidoku",
  `app.ENDS`; owner, alpha.2), Hide leaving a pill above the tab bar,
  setup one full screen a step. Featured's large title keeps one row with
  Search, News, Add IPA and Sources beside it, and is made smaller where a
  language's does not fit (`fitText`; owner, alpha.2: "her dilde sığsın,
  sığmadığında da yazıyı küçültelim"). An app's icon on its page and in
  the task's square is a 360 px picture (`icons.BIG`; 120 px looked
  blurred there, owner, alpha.2). BariStore's navy
  (#15337F), very round corners, dark mode as the system's, OLED black
  option. An app's page: its icon (140 pt) beside its name, a wide navy
  Install with a download glyph under them, and under it, small, Install
  to LiveContainer with LiveContainer's own icon (owner, alpha.3, after a
  picture: the two buttons side by side were out of proportion), ending
  where the icon ends (owner, 1.4.0: it was under the icon's bottom; the
  developer and the version installed share a line), whole on one line in
  every language, its font smaller where it does not fit (`fitText`); on
  an iPad the icon and its column centred together, Install as wide as the
  column (it sat at the column's start under a centred name); a chip's
  words centred by their capitals (`text-box`; owner, 1.4.0); the
  version, options and App ID in Advanced (closed; the newest stable
  version, a track's when none is). Its screenshots open in a viewer that
  fits each to the screen and scrolls only sideways (it opened too big and
  moved up and down, alpha.3); back closes it. Options' Apple ID shows the
  account's name large, its email under it (owner, alpha.3), and under it
  Support BariStore (owner, 1.4.0-alpha.5; its words since 1.4.0: free, no
  ads, no tracking, support helps its development continue): Buy me a coffee
  (buymeacoffee.com/barismd) and GitHub Sponsors (github.com/sponsors/barismd),
  as README's and the website's Donate are (README's switching note gone for
  it; `.github/FUNDING.yml` for GitHub's Sponsor button). The second
  factor's code is six boxes in two groups of three, as iOS asks for one
  (one field under them, `one-time-code`, so iOS offers the code it got).
  While the keyboard is up the floating tab bar and the task's pill hide
  (`typing`), and the page is nudged back when it goes. Setup's steps
  and its other pages are as wide (owner, alpha.3: on an iPad some were
  wider), its language a centred button. Each glyph is drawn centred in
  its 24-unit box, so it stands in the middle of its circle or square
  (owner, 1.4.3: "nereye yuvarlak koysan ortalanmamış bir şey çıkıyor";
  Sources' sat 1.25 px high in its circle); a count in a circle has
  tabular figures. No blur anywhere (a backdrop
  filter is drawn again at every frame); cards and tiles have a hairline,
  no blurred shadow (WebKit painted it again at every frame of a view's
  entrance: 1.3.6, published again). The logo is `logo.png`, 512 px
  (owner, alpha.3: the old one looked poor on GitHub), rendered from
  `logo.svg`, which stays as its source; `icon.png` is it full-bleed, for
  the Home Screen Shortcut's icon (Options › Shortcuts and the website
  offer it to be saved: owner, alpha.3).
- **Use main profile** (owner, 2026-12-04, issues 26, 27, 28: "Keep App
  Extensions (Use Main Profile)", on by default, in Options and in an app's
  Advanced, with reused App IDs too): SideStore's PRs 1012 and 1013 and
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
- The App ID, in an app's Advanced (owner, 1.3.4-alpha.2: a Reuse row for each App
  ID took too much room): its own or a new App ID, Replace, one **Reuse an
  App ID ›** row (the one picked shows in it), Custom App ID. Its page names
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
  SwiftSupport/ and Symbols/ are for Apple's store. A bundle's
  SC_Info/Manifest.plist keeps only the FairPlay files (.sinf) the IPA still
  has, as AltStore and SideStore leave it (1.3.6-alpha.1,
  `bundle._drop_missing_sinf_paths`). A bundle keeps the keychain access
  groups it came signed with, under this team, those its profile allows,
  as AltStore and SideStore sign it (1.3.6-alpha.2, issue 36:
  LiveContainer's 128). An app that came signed with app groups gets the
  first of them under this team (`group.x` as `group.x.TEAM`, assigned to
  its App IDs, in its profile and ALTAppGroups), as AltStore and SideStore
  give them (1.4.1; a user: LinPad, iSH's code, failed at its file system
  with BariStore and not with Feather: its AppGroup.m reads the group from
  its own signature, and without one it has no container for its Linux).
- **Languages** (owner, 2026-12-04: English, Spanish, Portuguese, Turkish,
  Chinese, Arabic, Japanese, Russian, French, "hem sitede hem uygulamada",
  right, in place and consistent, nothing translated that need not be): the
  page's texts in `baristore/lang/<code>.json`, keyed by the English text:
  `t()`, `plural()` (each language's plural forms) and `tr()` for what the
  store says (the whole text, else a key with {0}…, else sentence by
  sentence; what has no key, as a technical cause, stays English); a
  command's answer (`refresh`, `openjit`, a Shortcut's notification) with
  the same catalogs (`texts.py`; owner, 1.4.0-alpha.2). The
  device's language (CoreFoundation's list, `ashell.languages()`, then the
  web view's) unless one is chosen on setup's first page or in Options
  (`language`). The website's in `docs/lang/<code>.json` (`data-t`,
  `data-ta`), chosen in its menu or the browser's. Each language uses iOS's
  own words (TR aygıt, eşle, Kestirmeler, araç takımı; RU «Быстрые
  команды»; JA App, デバイス; ZH App, 拷贝, 还原); names (BariStore, a-Shell,
  Clash Mi, "loopback VPN", LiveContainer, App ID, the JIT scripts, a source's tracks as
  it names them, "Nightly" too: owner, 1.3.4-alpha.2, "gecelik"), commands
  and what other apps show in English (Execute Command, Open the app,
  Execute Long Command, Clash Mi's Add Profile Link, Buy me a coffee, GitHub Sponsors, the old
  builds' Switch to a-Shell) stay English.
  Arabic right to left; a tag or an identifier there takes its own
  direction, and chevrons point the other way. Anisette: Automatic or Manual.
  What goes to the device or into BariStore is "Sending", never "Uploading"
  (owner, 2026-12-05: nothing goes to a server). `tests/test_lang.py` checks every catalog against the page and
  the website. Pull request 24 (a contributor's languages for the page) was
  compared text by text: its better wording is in; its loading (a list from
  the server, an en.json) and words iOS does not use were left. Traditional
  Chinese (`zh-Hant`, issue 42; 1.4.0) is made from the Simplified catalog:
  Taiwan's iOS words first (裝置, 設定, 憑證, 捷徑, 子母畫面, 描述檔, 區域網路),
  then ICU's Hans-Hant for the rest; zh-TW, zh-HK, zh-MO and zh-Hant take it.
- **Options › Help** (owner, 2026-12-04): Report a problem, Request or
  suggestion, Log. A report opens a new GitHub issue in the browser, for the
  user to check and submit (`doctor.issue`: titled "[Bug]" or "[Feature
  Request]" as issue 22 was, BariStore's version, the app, the device's model
  and iOS, the log in a <details>; the Apple ID, its owner's and team's names
  and the device's name taken out; the log's oldest lines left out to fit
  GitHub's link, and the whole report copied then). Send logs is a toggle, on
  at first; off, sending offers to turn it on and goes on without it too.
  Photos (owner, 1.4.0-alpha.5): up to four, shown small; a link cannot
  carry them, so the page copies them as one PNG (side by side when more
  than one) and the issue's text says where to paste it; the report is then
  not copied too (the clipboard holds one thing). Where the page cannot
  copy a picture, it says to add them with GitHub's own button.
- **BariStore's source** (owner, 1.4.3: GitHub's API answered 403 now and
  then, its rate limit, for the apps the store read from it; no unofficial
  sources, "Nuvio Enhanced sayılmaz" as its own source is its own;
  popular open-source apps not in the store yet, a project's own source as a
  default where it has one; BariStore's announcements as its news):
  `store.OWN`, the `altsource` branch's `apps.json` (raw.githubusercontent,
  no API), made by its `build.py` from `config.json` and the projects'
  releases (the API with Actions' token, as 1.4.2's picks read them: the
  newest stable release with a stable tag and its asset, the `nightly` tag
  as a track, the same warnings; Stremio from dl.strem.io's own source, its
  IPA hashed once), every hour by `.github/workflows/altsource.yml` (GitHub
  runs a schedule from main only; a push to `altsource` runs it at once). An
  app that cannot be read keeps its last entry. A default source (the
  first of `store.DEFAULT_SOURCES`; a list from before takes it in once),
  listed first in Sources (`store.listed`) with BariStore's logo, removed
  as any other and suggested again then (owner, 1.4.3: "BariStore'un
  kaynağı da silinebilsin"; alpha.1 and alpha.2 kept it); a `baristore`
  beside an app
  (`key`, `bundleIdentifier`, `copy`) and a version (`warning`) is read from
  it alone: the keys and versions are 1.4.2's picks', so installed apps keep
  their updates and no false one shows, and an installed app whose origin
  was a pick or a retired source is BariStore's (`install.installed`). Its
  `featuredApps` are the recommended ones. Its news has `localized` (a
  language's title and caption, `told` on the page). In it: LiveContainer
  (+ SideStore), LiveContainer2 and 3, SideStore, AltStore Classic, and
  apps with no source of their own: Madeira, LinuxRunner, Stremio (its own
  source is for AltStore PAL, Apple's encrypted packages). Andarium
  (imxieyi/Kernarium's `sideload/source.json`) and LinPad
  (fspecii/LinPad's `release/source.json`, owner: "linpad de ekler
  misin?") joined the defaults; gorlev's Stremio source (unofficial) is
  taken out once where it was a default (`store.RETIRED`), kept where added
  again. Install to LiveContainer of its apps sends their IPA's address
  (`livecontainer://install`), as the picks did.
- **Sources** (owner, 2026-12-04): a source is tapped to see its own apps.
  ARMSX2, Nuvio, Nuvio Enhanced and Stremio joined the defaults (the
  addresses their READMEs and site give; Stremio's from BariStore's source
  since 1.4.3, above). One source is never listed twice: addresses are
  compared as files (`store.address`: http or https, www., the case of a host
  or of a GitHub owner and repository, GitHub's raw, blob and refs/heads
  forms), one AltSource `identifier` is one source (a second address is kept
  in its `also`), a default joins only when the list has it under no
  address, and adding one the list has says so. A source's row swiped left
  shows a red Delete, as iOS's lists do; swiped all the way, it asks first
  (owner, 1.4.0-alpha.5: a source could only be removed at the end of its
  apps). The row follows the finger from where the swipe began, Delete
  riding its trailing edge, and a row held is lit, not faded (owner, 1.4.0:
  the swipe was not smooth; a press's fade showed the red through it). The
  row and Delete move by `translate` alone and settle together (owner,
  1.4.1: still laggy, low fps: Delete moved by layout at every frame, the
  row's width was read at every move, and a press's transition took the
  row's, which jumped back when let go). A source's apps come 30 at
  a time as it is scrolled, as Featured's (1.3.5-alpha.1, a user: a big
  source lagged and crashed the store; 795 rows drawn at once took 1.26 s
  and 300 ms a frame).
- **News** (owner, 1.4.0: as SideStore's and AltStore's News; BariStore's
  own in its source since 1.4.3): what the user's sources post (an AltSource's
  `news`: title, caption, date, tintColor, imageURL, url, appID), newest
  first, ten a source (`store.parse_news`), the newest large when it has a
  picture (owner, 1.4.3: the first with a picture, an old SideStore story,
  stood large over newer ones); a story of BariStore's names every app it
  is about (`baristore`: {"apps"}; owner, 1.4.3: its new apps' story showed
  Madeira alone), kept beside the catalog
  (`news.json`; a source that does not answer keeps its own). News is a
  page of Featured, its newspaper button at the top beside Search (owner,
  1.4.0-alpha.2: off the tab bar); the button's dot says there is news not
  seen yet. A story opens a page of its own (owner, alpha.3: some opened
  their app's page, some a link that had nothing to do with them, some a
  dead one): its picture, its whole caption, its source and date, its app
  if a source has it, and Open in Safari for its link (http or https with
  a host). News › its sources: a switch for each source's news
  (`news_off` in settings.json), the source and its apps kept (owner: "ipa
  kaynağından bağımsız olarak kaynak silinmeden"); sources are added and
  removed in Featured.
- **The saved sign-in** (owner, 1.4.4: "en son bi şekil apple reddederse
  oturum açma istesin"): BariStore keeps no password; its session is the
  Xcode token, renewed with the anisette identity that signed in, whose
  headers another server gives when its own does not answer (issue 53,
  below). When Apple refuses the session (its answer to the renewal: a
  Status such as -22406, a token refused or unreadable, HTTP 401:
  `gsa.SessionEnded`; the developer services' 1100 "Your session has
  expired" or HTTP 401: `portal.SessionEnded`, the account marked
  `ended`), the task that met it (`App.run_job`; not sign-in) asks Apple
  for a new token first (after 1100), else asks for the Apple ID's
  password on the page (a question of its own, `password`), signs in as
  setup does (the team kept, the second factor asked as there) and runs
  once more. Cancel says to sign in again in Options; a Shortcut's
  command says to open BariStore. A network, anisette or URL bag failure
  asks nothing: "Couldn't check the saved sign-in (…). Try again."

## From rootshell's 1.2.x (ported) and what stayed rootshell's

Ported (not in Open Minis 1.1.2): the second factor's ways (each trusted number
texted or called, the devices, again; a 412 naming the number Apple has;
-22979/-22981 keep the last code; a refusal before any choice is NoCode so the
other client is tried; an Apple ID with nowhere to send a code is NoCode at
once); `au=repair` is signed in (an Apple ID without a second factor; it wins
over hsc 409); the current-Mac client claim and the advertised one, Android
anisette servers refused, anisette servers chosen and added in Options
(here also an identity's headers from another server when its own does
not answer, 1.4.4); the
Shortcuts (`baristore`, `baristore refresh`, here a-Shell's Execute Command);
`baristore refresh` in the terminal or in the running store; why iOS stopped
the store, said once on the page, in the log and in a task that failed
meanwhile; Local Network asked before the first pairing; Wi-Fi checked at
every pairing and every task with the device (1.2.0 kept the start's
answer; JIT goes in Airplane Mode too since 1.4.0-alpha.2, § a-Shell); no knocking on every port on mobile data
or with LocalDevVPN off (1.2.0/1.2.1); certificate export/import
(.p12; since 1.4.3 also as .bscert for BariStore on another device, as iOS
takes a .p12 sent by AirDrop for a profile to install: Options › Apple ID ›
Certificates, the same file under another name, imported as one) and the
certificate list; LiveContainer's certificate, its sources and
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
- Coming back in front, a-Shell reloads the page its web view shows
  (SceneDelegate's sceneWillEnterForeground: `reloadFromOrigin`), and it has
  no handler for a web view whose process iOS ended: a reload that finds no
  listener leaves such a page white (1.3.6-alpha.1, `Web.watch`).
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
  (Refresh all ran so on the owner's device), or in a-Shell itself: it
  handles the intent in the app too (AppDelegate's
  `application(_:handlerFor:)`, INIntentsSupported; the handler keeps its
  own session beside the terminal windows), and iOS 27's Execute Long
  Command runs in the app (`allowedExecutionTargets [.main]`, "iOS may
  cancel work that does not report progress"; read in holzschu/a-shell
  2026-12-11). Either way a store in another window can be stopped by iOS
  while the command runs (above, a Shortcut's task); a command started from a
  Shortcut begins in the App Group folder (BariStore moves to Documents).
  With "Open the app: Yes" an automation does not run while the device is
  locked; with No it does (issue 33; owner, 2026-12-06), as
  docs/shortcut.md's Refresh all has it.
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
- Execute Command with "Open the app: No" is a SiriKit intent
  (ExecuteCommandIntentHandler, in a-Shell's extension or in a-Shell itself,
  both list it): its handler has 10 seconds, launch included (Apple, WWDC20
  "Empower your intents"), then Shortcuts says "The operation took too long".
  A refresh that asks Apple and the device can take longer. Execute Long
  Command (iOS 27, a-Shell-LongCommands, read 2026-12-11) runs in a-Shell
  itself (`allowedExecutionTargets [.main]`, `performBackgroundTask`) for as
  long as it takes, if it reports progress: "iOS may cancel work that does
  not report progress" (App Intents: about 30 s without). a-Shell's
  `progress N/M text` reports it, found by the ios_system session it runs
  in (outside Execute Long Command it does nothing); a cancel takes effect
  only between commands. Clash Mi's ON/OFF (its control's
  StartVPNServiceIntent) is a Shortcuts action too, but did not work in a
  Shortcut on the owner's device (1.4.2); iOS's Set VPN connects any VPN
  Settings › VPN lists, and goes on before it is connected.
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
  Other VPNs loop back too, with a rule for 10.7.0.1 (1.4.0-alpha.5, their
  sources read 2026-12-10): Clash, Surge, Loon, Shadowrocket and Quantumult
  X with an IP rewrite `reflect` (every packet, as LocalDevVPN), sing-box
  and mihomo's `loopback-address` (Karing, Clash Mi) TCP alone (sing-tun's
  TCPForwarder swaps a TCP packet's addresses and lets the rest go on). So
  `session.looped` asks a datagram and a TCP connection at once (UDP alone
  said "not connected" behind Karing), and any utun or ipsec interface with
  an address is a VPN's tunnel (a proxy's 198.18.0.1 or 172.19.0.1; a 10.7
  one first, `netinfo._is_vpn`).
- iOS gives RemotePairing the first free dynamic port at boot (usually 49152;
  a restart gives it back) and answers only a few hundred connections to
  closed ports a second: the search (`session._sweep`) opens connections
  without waiting for each, at most 250 a second, and tries the silent ones
  again slower.
- Off Wi-Fi a task with the device says "Not on Wi-Fi" at once
  (`session.NO_WIFI`), a Shortcut's answer too (owner, 1.4.0-alpha.2:
  1.4.0-alpha.1 tried a paired device on mobile data for issues 34 and 39,
  and the owner had it taken out; StikDebug and the JIT guides say "Wi-Fi
  or Airplane Mode": the device's lockdown takes no new connection when
  mobile data is its only network). JIT alone goes in Airplane Mode too: no
  Wi-Fi address and no mobile data (`netinfo.cellular_up`), only the port
  saved and 49152 (mDNSResponder's question goes to the Wi-Fi address, and
  the ports are not searched), a refusal there saying to join Wi-Fi
  (`session.OFF_WIFI`). Pairing needs Wi-Fi. Untested on device: JIT in
  Airplane Mode; whether an app served on a TXM device keeps its JIT when
  mobile data comes on after (without TXM the debugger has let go by then).
- WebKit (a-Shell's web view) paints the page in tiles; back in front, or
  short of memory, it left some unpainted: black above, the page under a
  task drawn below (the owner's screenshot and recording on 1.3.6). The page
  draws nothing with a backdrop filter or a blurred shadow, moves one layer
  at a time, and, coming back in front, changes the root's colour for two
  frames, too little to see, so all of it is painted again (`repaint`; a
  transform on the root made the page black itself), then scrolls one
  pixel and back, at once and 0.7 s later (`nudge`: on alpha.4 the black,
  rare, went when the owner scrolled). Untested on device.

## Layout

`baristore/` the package (version in `__init__.py`): `command.py` (the
`baristore` command, copied to `~/Documents/bin`), `launcher.py` (runs it again
into a new build), `main.py` (the commands, the window), `app.py` (the store's
state and tasks), `web.py` (the page's server, shares), `page.html` (the page,
its Picture in Picture), `ashell.py` (a-Shell's commands), `held.py` (iOS
stopping a-Shell), `awake.py` (silent audio while JIT is served), `update.py`,
`store.py`, `install.py`, `icons.py`, `lcapps.py` (LiveContainer's apps), `doctor.py`, `texts.py` (command answers
in the page's language), `state.py`, `log.py`, `http.py`, `der.py`,
`crypto.py`, `srp.py`; `apple/` (anisette, GrandSlam, developer portal);
`sign/` (code signature, bundles, zip, PKCS#12); `device/` (RemotePairing,
TLS-PSK, TCP, RemoteXPC, session, services, JIT, imported JIT scripts); `pairing/` (the pairable
host, its ways, the Pair flow); `switch.py` (a switch file from Open Minis or
rootshell); `png.py` (PNGs without Pillow, for a-Shell mini); `lang/` (the
page's languages); `certs/`, `logo.svg`, `logo.png`, `icon.png`. `tests/` (Linux),
`tests/peers/` (the Rust peers). `docs/`: the website (`index.html`, `logo.png`,
`icon.png`, `screens/`, `readme/` (README's pictures),
`lang/` its languages, `install.sh` the install line's script,
`loopback.yaml` Clash Mi's loopback profile) and the guides.
`.github/workflows/release.yml`: tests, then the release;
`.github/workflows/altsource.yml`: BariStore's source, every hour (the same
file on the `altsource` branch); `.github/FUNDING.yml` GitHub's Sponsor button.

## Rules

- Every test passes on Linux, with a-Shell's `cryptography` 3.4.8 too:
  `for t in tests/test_*.py; do python3 -I "$t"; done`. With `ORACLE=<binary>`
  SRP, SipHash and OPACK are checked against the Rust build's code: copy them, then
  build `tests/peers/oracle`:
  `mkdir -p tests/peers/oracle/main-src && for f in srp.rs siphash.rs pairing/opack.rs; do git show v1.2.4:src/$f > tests/peers/oracle/main-src/$(basename $f); done && (cd tests/peers/oracle && cargo build --release)`.
  `SMOLPEER=<binary>` (`tests/peers/smolpeer`, `cargo build --release`) runs
  the TCP stack against smoltcp; `BARISTORE_RUST=<rootshell's baristore, native>`
  compares signatures page for page. `SWITCH_FILE=<a file 1.2.4 or 1.1.3
  made> SWITCH_PASSWORD=<its password>` opens and checks a real switch file
  (test_switch.py): make one with their store natively (`cargo build`,
  `HOME=<a home> target/debug/baristore`, then the page's Switch to a-Shell or
  `/api/action` `switch_export`). Check the page (every page, the Picture
  in Picture faces, Reconnecting…) in Chromium after changing it, and its
  motion in WebKit too, which Chromium does not show (1.3.6: shadows
  painted at every frame): `apt-get install webkit2gtk-driver xvfb`, then
  WebKitWebDriver drives `/usr/lib/x86_64-linux-gnu/webkit2gtk-4.1/MiniBrowser`
  (`--automation`) under `xvfb-run`; count requestAnimationFrame frames in
  the 0.9 s after a tab's tap.
- No dead code, no extra files. Only what a-Shell needs lives on main.
- Never commit secrets, pairing records, keys, profiles or IPAs.
- Bump `VERSION` in `baristore/__init__.py` on every functional change: the
  installed stores update to what main's `__init__.py` says.
- Say "untested on device" until the owner confirms.

## On device

1.4.4 (2026-12-12; issue 53: "ani3.stikstore.app: it did not answer in
time" at an install, "Apple did not accept the saved sign-in (… it did
not answer in time)", then "no anisette server answered" at sign-in;
owner: "bir anisette çalışmayınca diğerini deneme olmuyor mu") was
released to main by the owner ("1.4.4 maine yolla bitince"), with no
alpha on the test branch; each untested on device:

- Sign-in tried every server and claim, but a saved session asked only
  the server that signed in (its identity's), and a task failed when it
  did not answer. The v3 servers keep nothing: an identity is its
  identifier and `adi_pb`, and a server on the same ADI computes the same
  machine. Checked here on 2026-12-12: an identity ani3.stikstore.app made
  gave the same X-Apple-I-MD-M on ani2.stikstore.app, ani2.iloader.app,
  ani.iloader.app, ani.jkcoxson.com and mac-ani.jkcoxson.com, and Apple
  answered their headers for a made-up account with -20970 (it read the
  request), under both claims; anisette.lillq.me answered -45061 (another
  ADI). So the identity's headers come from another of BariStore's
  servers when its own does not answer (`Anisette._ask`; Manual: only the
  chosen server), and that one stays asked; a saved session takes its
  client info from one whose identity file is the same
  (`anisette.advertised_for`). A server that cannot use the identity is
  passed over: only the identity's own server can say it is lost (-45061,
  forgotten and provisioned again, as before). Checked on Linux against
  local servers (tests/test_apple.py) and here against the real ones (an
  identity whose server was made unreachable: ani3 answered for it, the
  same machine, Apple's -20970). The server that answered is kept with
  the identity (`via` in its file), so the next run asks it first; the
  route keeps what its server advertised (`anisette-server`: the server,
  the claim, the client info, the user agent), so a saved session needs
  no answer from it to go on (a route from before has two lines: its
  server, else a fallback with the same identity, is asked).
- Apple ending the saved sign-in asks for the password in the task
  (above, The saved sign-in); "Apple did not accept the saved sign-in
  (…)", said for a refusal and a timeout alike, is gone. Checked on Linux
  (tests/test_apple.py: each refusal and each failure that is none, the
  developer services' 1100 and 401, a new token first, the password, its
  Cancel, an unrelated failure not run again) and the question in
  Chromium (English, Turkish, Arabic; light and dark; what is typed kept
  through a redraw). What Apple answers a session it ended is the
  device's.
- "no anisette server answered" came when no attempt was made at all:
  every server answered its client info and Apple's URL bag
  (gsa.apple.com) failed each time, logged only. Now sign-in says the URL
  bag's cause and stops at its second failure (no server changes Apple's
  answer; up to 26 tries of 60 s before). The URL bag answers every claim
  here (2026-12-12).
- The servers on 2026-12-12 (here): BariStore's seven answered in
  0.2-0.7 s (a fresh identity 2-3.5 s) and Apple took each; of SideStore's
  list, ani.sidestore.io, .zip, 846969.xyz and new.ani answered 502 at
  provisioning, ani.sidestore.app took 6-7 s a request, win.ani reset.
  Why ani3 did not answer the user is not known (their network, or the
  server then).

1.4.3 (1.4.3-alpha.1 and alpha.2 on the test branch) was released to
main by the owner (2026-12-12: "main'e 1.4.3 yolla. bitti her şey zaten",
without another alpha), with `.github/workflows/altsource.yml`, so GitHub
runs BariStore's source every hour from main (its commits go to the
`altsource` branch alone). A 1.4.2 store takes BariStore's source in once
and its apps from GitHub's releases keep their updates from it (above;
tests/test_store.py). The changes after alpha.2, each untested on device:

- My Apps › an app's page: its head as Featured's (above). Measured in
  Chromium at 390 and 1180 px and in WebKit at 390 px: the icon, the
  column, Refresh and Open with JIT where Featured's icon, column, Install
  and Install to LiveContainer are; a long name puts them under the icon,
  as Featured's. In LiveContainer's app page was left as it was.
- BariStore's source can be removed (above): a row with Delete, Remove
  source on its page, the note of alpha.2 gone; removed, it is under
  Suggested (tests/test_store.py: it joins 1.4.2's list once, stays
  removed, comes back first).

1.4.3-alpha.2 on the test branch (2026-12-11; the owner's notes on
alpha.1), each untested on device:

- Glyphs off their circle's or square's middle (Sources' in Featured and
  News, 1.5 units of 24 high; star, key, certificate, games, utilities,
  stores, social, heart, cup, extensions, sparkle, person, refresh and
  Wi-Fi, warning and lock a little): each drawing moved to its box's
  middle, measured in Chromium (every glyph's box in the middle, but the
  back chevron and the moon, drawn so). Text in pills was not moved: SF's
  capitals stand in the middle of its line box (its ascent, descent and
  cap height).
- My Apps' updates banner without its count (above); the website's and
  README's My Apps pictures without it too (painted over with the
  banner's colour, the rest as it was).
- BariStore's source: why it stays, under Sources and on its page, every
  language; the line between it and the next source (missing in alpha.1).
- News: the newest story large, no older one over it; BariStore's new
  apps' story shows Madeira, LinuxRunner, Andarium and LinPad
  (tests/test_store.py; checked in Chromium).

1.4.3-alpha.1 on the test branch (2026-12-11; the owner's requests after
1.4.2), each untested on device:

- BariStore's source (above): its apps no longer come from GitHub's API on
  the device. Checked on Linux (tests/test_store.py): 1.4.2's catalog and
  installed apps read with the source in the picks' place (the same keys,
  no false update, the origin moved to it), a source that does not answer
  keeping its apps, gorlev's taken out once, the extension read from it
  alone, its news in the page's language; `build.py` run here for Stremio
  (dl.strem.io); the projects' releases are read by the Action (GitHub's
  API cannot be reached from here). The schedule runs once main has
  `.github/workflows/altsource.yml`.
- No releases for Open Minis and rootshell (above): `release.yml` attaches
  no file, `docs/switching.md` and the guides point to their tags, the
  install line says their stores keep working.
- An iPad's swipe from beside the sidebar (above). Checked in Chromium at
  1180×820 with touches: back from the strip, from the page, from its bar
  and after a slow drag let go half-way; nothing from the sidebar, a move
  up or down at the strip, or a short one; Arabic's strip on the right; the
  bar's back still tapped. The device's own swipe is the device's.
- In LiveContainer: the update's circular arrow and versions, reading in
  the list alone, an app's page (above). Checked in Chromium at 320, 375,
  390 and 1180 px with long versions (whole at 390, wrapping at 320) and in
  WebKit (55-56 frames in 0.9 s, as before).
- "Certificate" for "enterprise certificate", and the .bscert export
  (above), every language; checked through the page's route
  (tests/test_web.py: both names, the file read back as a PKCS#12).
- Refresh's speed (owner: "Bir şey bulamazsan değiştirme"): compared with
  SideStore, AltStore and AltServer, nothing found to change: what can be
  asked at once is asked so, the quick refresh asks only for profiles, the
  anisette headers and the device's connection are reused, LiveContainer's
  icons are kept by version. Its time is the anisette server's, Apple's and
  the device's.

1.4.2 (1.4.2-alpha.1 to alpha.3 on the test branch) was tried by the
owner on their device and released to main (2026-12-11: "Her şey tamam.
Main'e pushla."): Refresh all from the Shortcut as Execute Long Command,
Clash Mi with BariStore's profile. Clash Mi's ON/OFF did not work in the
Shortcut ("clash shortcuts on/off çalışmıyor. set vpn'e geç"), so 1.4.2
has, untested on device:

- The Shortcuts' first step is iOS's Set VPN: Connect, Clash Mi (above),
  in Options › Shortcuts, docs/shortcut.md and the website, every
  language. Set VPN goes on before the VPN is connected: a task asks the
  loopback again for up to 5 s (tests/test_device.py: a VPN up a second
  later is waited for). That Set VPN connects Clash Mi in time is the
  device's.

1.4.2-alpha.3 on the test branch (2026-12-11; the owner on alpha.2:
Refresh all works, "refresh düzeldi"; Clash Mi refused the profile,
"Invalid yaml: proxies and proxy-providers not found"), untested on
device:

- The profile has `proxies: []` (above): Clash Mi's check reads the
  text for those words alone. mihomo passes it (`-t`). The page's Add
  manually showed the website's link, which main does not have yet: the
  store's own now, from its branch. That Clash Mi takes the profile and
  reaches the device are the device's.

1.4.2-alpha.2 on the test branch (2026-12-11; the owner on alpha.1: the
Shortcut still failed, with a-Shell closed from the app switcher too;
Clash Mi chosen, its ON/OFF in Shortcuts, no Wait), untested on device:

- Execute Command has 10 seconds (§ a-Shell): with a-Shell closed the
  command refreshed in its extension and a refresh longer than that took
  too long all the same. Refresh all is Execute Long Command now, and the
  command reports its progress there (above); a store running in a-Shell
  takes the task when the command runs in a-Shell itself. Checked on
  Linux (tests/test_web.py): the count grows once a second with the
  task's step, a-Shell's refusal stops the reports, a typed command makes
  none, the words reach `progress` with no quote; a hidden store takes the
  task only from its own process. Refresh all from the Shortcut works on
  the owner's device (alpha.2); whether Execute Long Command runs while
  the device is locked (Refresh by itself) is the device's.
- Clash Mi with `docs/loopback.yaml` (above) in setup, Options › Loopback
  VPN, the website, README and the guides, every language; the page
  checked in Chromium (Loopback VPN with Add manually, Options › Shortcuts)
  in English, Turkish, Arabic and Russian, the website in English, Turkish
  and Japanese. That Clash Mi takes the link and reaches the device are
  the device's.

1.4.2-alpha.1 on the test branch (2026-12-11; the owner's screenshot:
Refresh all from a Shortcut with a-Shell mini left in the app switcher;
issue 48 may be the same), untested on device:

- A Shortcut's task goes to the running store only while its page is in
  front (above). Reproduced on Linux with the real server and the old
  build, a-Shell's stop played by SIGSTOP and a Refresh all of 3 s: the
  store took the task and stopped 1 s in, the command still waited at
  40 s (the Shortcut's "took too long"), and the store, let go on,
  refreshed ("Apps refreshed", as the owner saw); this build refreshes
  in the command in 3 s. A store stopped before the command: 4.5 s, not
  7; a store in front: its own task, as before; one left 1 s into its
  task: "BariStore stopped answering." at 18.5 s, not 85.6
  (tests/test_web.py: the page's front, the task's place, a stopped
  store's 1.5 s). The page's hidden polls checked in Chromium (front
  while shown, not once hidden, again once shown). Where a-Shell runs the
  command on the device, and whether Execute Long Command needs progress
  reported, are the device's.

1.4.1 (2026-12-11; the owner's notes on 1.4.0's website and store, two
users' comments; owner: "main'e pushla. 1.4.1 Yeni branch açma"), each
from its cause, untested on device:

- My Apps' updates banner: its number and chevron sat 4 and 2 px right of
  In LiveContainer's, its glyph and text 2 and 12 px left of the rows'.
  The same columns now (measured in Chromium and WebKit); the website's
  and README's My Apps pictures have the new banner (the old picture with
  the banner rendered again pasted in, the rest as it was).
- A source's long name ran over ‹ Sources once scrolled: the title is
  measured between the bar's sides (`fitBar`). Checked at 375, 390 and
  1180 px, Arabic too, and on an app's page (its Install on the right).
- The source rows' swipe lagged (the owner's recording: about 30 frames a
  second while dragged, the row jumping back when let go): above. In
  Chromium with touches no layout during a drag (0.87 a move before) and
  the row and Delete together as they settle; in WebKit 29 frames in the
  0.45 s of the settle. A full swipe still asks, a tap still closes.
- Clash's profile sentence is gone and Add manually holds the rest
  (above), every language; the website's code boxes start where their
  step's text does (they were 44 px to its left on a phone) and break a
  long link where a 320 px screen needs it.
- The website's screens tabs ran over each other in Turkish and Russian at
  375 and 390 px: where one row does not hold the names they take two,
  three and two (`fitSeg`); checked in all ten languages from 320 to 1280
  px, with a scan for anything else running out of its box (Russian's
  title at 320 px, smaller now).
- Sign-in's anisette servers: new.ani.sidestore.io did not answer a user's
  signing (they chose another server in Options) nor here; the list is now
  the servers that answered every check here on 2026-12-10 first
  (ani3.stikstore.app, ani2.stikstore.app, ani2.iloader.app,
  anisette.lillq.me: four sign-in checks of each claim from a fresh
  identity, Apple answering for a made-up account), then ani.iloader.app,
  ani.jkcoxson.com and mac-ani.jkcoxson.com (timeouts, 502 or up to 26 s);
  anisette.lillq.me is SideStore's list's and SideInstaller's, ani2.iloader
  iloader's. A store signed in through new.ani keeps it for its saved
  session (its tokens belong to that identity); signing in again tries it
  first, then the list.
- LinPad (a user, iPadOS 27.0.1: it failed at its file system with
  BariStore, not with Feather): its group, as above. Checked by signing
  its IPA (LinPad 1.0, `iSH ARM64`, group.com.valentinneagu.ish.arm64)
  here against a fake portal: the app's App ID gets
  group.com.valentinneagu.ish.arm64.TEAM, its signature and ALTAppGroups
  carry it. Apple's answer and LinPad's start are the device's.

1.4.0 (1.4.0-alpha.1 to alpha.5 on the test branch) was released to main
by the owner (2026-12-10: "Bittiğinde 1.4.0 main'e pushla yeni branch
açmadan"; "Pushlarken düzelt"), with the changes below after alpha.5, each
untested on device:

- The donate words (no "spare time", no "sponsorship"; its support helps
  its development continue), Options › Loopback VPN under Install options,
  the shorter website (above), Options › Shortcuts named so in
  docs/shortcut.md and the website.
- An iPad's Install, the head of an app's page on a phone, the chip's
  words (above). Checked in Chromium at 375, 390 and 1180 px in all ten
  languages (Install to LiveContainer at 11 px in Russian and Japanese on
  a 375 px phone) and in WebKit.
- The iPad's swipe from the pane's edge (above): checked in Chromium with
  touches (from the edge and from the page; the sidebar stays; the bar's
  back still tapped over the strip). Why a swipe on the page did nothing on
  the owner's iPad is not known; the strip is the device's to prove.
- The source rows' swipe (above): checked in Chromium (no jump at the
  start, Delete from its start, ten languages' Delete within 88 px) and in
  WebKit.
- The loopback words (above); the screenshots framed as the device shows
  them (above), README's at 900×1560.

1.4.0-alpha.5 on the test branch (2026-12-10; the owner's notes on
alpha.4 on their device, and their requests), each from its cause,
untested on device:

- LocalDevVPN is no longer in the App Store, and Karing's loopback did not
  connect: any loopback VPN now (above, § a-Shell), "loopback VPN" in the
  page, its messages, the guides, the website and README, in every
  language; Clash with BariStore's module on the website, in setup and in
  Options. Checked: the TCP echo against a local listener, a Clash tunnel's
  198.18.0.1 found as a VPN (tests/test_device.py, test_pairing.py).
  Clash's module seen working by the owner (2026-12-10); Karing is the
  device's.
- The certificates could not be seen off Wi-Fi: the list Apple gave last
  is kept (`certificates.json`, forgotten at sign-out) and shown at once,
  "As Apple listed them on …", while Apple is asked again. A kept
  connection the network dropped is no longer taken again (`http._dropped`,
  as urllib3 does): a request on it waited out its whole timeout.
- My Apps' layout and feet (above).
- In LiveContainer's icons and an app's first launch with JIT (above).
  Checked with LiveContainer's folders as house_arrest shows them (a fake
  AFC): the widest icon, a CgBI one's size, the container made once.
- The black page after the background (above, `nudge`); the keyboard: the
  tab bar and the pill rode on it (above, `typing`). Checked in Chromium;
  WebKit's tiles are the device's.
- The second factor's code boxes; a source swiped to delete; photos in
  Help; Support BariStore (above). Checked in Chromium: a short swipe opens
  a row and a tap closes it without opening the source, a full one asks;
  the boxes as a code is typed and at six; two photos sent as one picture
  on the clipboard; light and dark. Copying a picture in a-Shell's web view
  is the device's.
- README and the website: the switching note's place is Donate now; the
  screenshots are alpha.5's.

1.4.0-alpha.4 on the test branch (2026-12-10; the owner's notes on
alpha.3 on their device, and two requests), each from its cause, untested on
device:

- Options' Apple ID card sat closer under its title than My Apps' Updates:
  the same space now (measured in Chromium).
- An app's page: the name and developer centred over Install; with no
  Install to LiveContainer under it, the name larger (27 px), where Install
  ends the column and left a gap.
- The Home Screen Shortcut's icon looked poor: `icon.png` is 1024 px now,
  rendered from `logo.svg`.
- A swipe from the left at a tab's home slid the same page in, froze 1-2 s,
  and the next one showed white (owner asked whether it can be stopped or
  sped up). WebKit's swipe cannot be refused from the page: it begins at
  the screen's edge whenever the web view has an entry to go back to (the
  guard, which a-Shell's own pan needs: without it a-Shell hides the page),
  and it waits for the picture of that entry, up to 3 s, before it lets go
  (WebKit's ViewGestureController, read 2026-12-09); a white one is an entry
  with no picture. The guard pushes the home again as before, and its
  picture is taken again 1.2 and 3.4 s after (the swipe's own picture is
  not taken while it shows), so the next swipe shows the home, not white.
  Checked in Chromium (the history as before); the swipe itself is the
  device's.
- My Apps › In LiveContainer, its app pages, `baristore openjit lc`, and the
  Shortcuts card's apps in LiveContainer (above). Checked in Chromium and
  WebKit with LiveContainer's apps as `lcapps.read` keeps them; reading
  LiveContainer and the JIT launch with `-selected` are the device's.
- Options › JIT scripts (above). Checked: StikDebug's functions, an app
  that quits, a script that errs, in JavaScriptCore on Linux
  (tests/test_device.py); import, choice and delete through the page in
  Chromium. JavaScriptCore through ctypes in a-Shell is the device's.
- README's and the website's screenshots and the website itself (above).
  Checked in Chromium at 390 and 1280 px, light and dark, Arabic, Russian,
  Japanese and Traditional Chinese.

1.4.0-alpha.3 on the test branch (2026-12-09; the owner's notes on
alpha.2 on their device), each from its cause, untested on device:

- Swipes (above): back one page at a time to the tab's home, nothing at
  the root (no white page), a page closed not opened again by a swipe the
  other way, a tab tapped opening at its home (an iPad's sidebar kept
  Options › Enterprise certificates open). The screenshot viewer is an
  entry too: back closes it. Checked in Chromium and in WebKit (WebKitGTK
  under xvfb): two pages deep, back, forward (stays), back, forward at the
  home (stays), back at the root twice, a tab left and come back to, a
  reload on a page.
- An iPad in landscape: a swipe moved the sidebar with the page; the
  page's own swipe moves the right pane alone now, the page under it drawn
  beside (above). The sidebar's search is gone. Checked in Chromium at
  1180×820 with touches.
- The tab bar had no motion as a page opened (it rose back at the
  return): it sinks away now (fades, drops 24 px, 96 %), as WebKit showed.
- The spinner jumped back at sign-in: the ring rests a quarter turn back
  (its progress starts at the top) and its turn went from there to 360°,
  450° a turn, then back. It turns from -90° to 270° now. Checked in
  Chromium across six steps of a task, in setup and in the store: one
  node, one animation, its time going on.
- Spinners with no app (signing in, Reconnecting…, an IPA added): a glyph
  in the ring, in the text's colour, no tile.
- Setup: its language a centred button (the globe, the language, a
  chevron), the system's list under it, no focus ring; on an iPad its
  other pages (Switching from another version?, Anisette, an enterprise
  certificate) were 1000 px wide and their bar moved by the sidebar's
  width: as wide as a step now (516 px of content each, measured).
- News: every story opens its own page (above); a link that is not http
  or https with a host is not offered.
- Options › Apple ID: the name large, the email under it (Apple's
  firstName and lastName, kept with the session).
- An app's page: the install buttons after the owner's picture (above).
- The viewer opened too big and moved up and down: each screenshot fits
  the screen, the strip scrolls sideways only.
- The store did not start again after the update from alpha.1 to
  alpha.2 ("BariStore stopped"), and two squares lay over each other.
  Not reproduced: the same update on Linux (a home with alpha.1, the
  page's Update) started alpha.2 at the same address. What could keep it
  from starting is made safe, and what still does is logged: the old
  build's listener could be made again by its watch while it stopped
  (`Web.stop` and `make_again` take one lock now, and nothing is made
  once it stopped), so the new build found its port taken and answered on
  another one the page did not know (a new build on another port now
  shows its page there); the restart waited for the device's session
  without end (2 s now); a new build that cannot start says why in the
  log (`launcher.py`). While "Reconnecting…", "Updated to …" or "BariStore
  stopped" shows, the task's square and its pill are hidden.
- The logo was a 256 px picture that looked poor on GitHub: 512 px now,
  and `icon.png` for the Home Screen Shortcut, offered there (above).

1.4.0-alpha.2 on the test branch (2026-12-09; the owner's notes on
alpha.1 on their device, and a user's question about JIT off Wi-Fi), each
from its cause, untested on device:

- The page's bar (‹ and the title once scrolled) went blank on pages that
  had slid in, though its back could still be tapped: WebKit stopped
  painting the bar's sticky layer inside the moving page. It is drawn over
  the page now (`#bar`, above). Checked in WebKit (WebKitGTK under xvfb):
  the bar painted after every push and pop, the tab bar hidden on a page
  and back at its tab's home.
- The edge swipe flickered, showed two tabs over each other, and at a tab's
  root left a white page: the page pushed no history of its own, so the
  web view's swipe went back to whatever it had (another tab's page, the
  page before BariStore's). Now the history is the open tab's pages, with
  a guard entry before them (above). Checked in Chromium and in WebKit
  (back, forward, back at the root twice, tab changes, a reload).
- A long press on a text lifted iOS's Copy and Look Up menu: only fields,
  codes and the log can be selected now. Texts garbled after a return from
  the background (not always) were not reproduced here; whether the history
  above ends it is the device's.
- The floating tab bar showed on pages over a tab's home; now only at the
  home, and its labels are 10 px (some languages' did not fit the lens).
- The task's square: no icon for a task without an app (signing in): the
  ring alone; the percent was shown twice (in the ring and under it): in
  the ring only; its title now says how it ended, in every language, as
  the Shortcut's answer does (`app.ENDS`, `texts.py`); a task that ended
  without a word shows no "Done." over its Done button.
- Refresh off Wi-Fi taken out (above, § a-Shell); off Wi-Fi Refresh all
  answers "Couldn't refresh all apps. Not on Wi-Fi. Join Wi-Fi and try
  again." at once, in the page's language, and the Shortcut shows it as a
  notification (its fourth step, Show Notification; docs/shortcut.md, the
  website, Options › Shortcuts). JIT goes in Airplane Mode too (a user
  asked; StikDebug says "Wi-Fi or Airplane Mode").
- News moved from the tab bar to a newspaper button at Featured's top;
  Featured's title keeps its row and is made smaller where it does not fit;
  Featured's second Sources row is gone (it is at the top).
- Long lists load 30 rows at a time (above); checked in Chromium with 71
  apps and 75 App IDs.
- Install to LiveContainer showed on LiveContainer2's and 3's pages: an app
  whose identifier starts with com.kdt.livecontainer is LiveContainer, its
  copies too. It shows only where LiveContainer is installed (as alpha.1).
- An app's icon looked blurred on its page and in the task's square (a
  120 px picture shown at 112 and 96 pt): 360 px there now.
- "Nightly" stays English everywhere (es, fr, pt, tr had it translated);
  "App IDs" was English in My Apps and an app's page in Turkish (not passed
  through the catalog).
- The website's screens are alpha.2's (three tabs; News a page).

1.4.0-alpha.1 on the test branch (2026-12-09; the owner's request after
1.3.6: Install to LiveContainer off Wi-Fi, the black page, issues 29, 30,
34, 38, 39, 40, 41, 42, iOS 27, news, Update all, the page made anew),
untested on device, each item from its cause:

- The page made anew (above: "iOS Klasik", the floating tab bar, an iPad's
  sidebar, pages instead of sheets, icons, the task's square, the ring in
  the icon's shape). Checked in Chromium (every page, light and dark, 390
  px and an iPad's width, Arabic) and in WebKit (WebKitGTK under xvfb): no
  black page; a tab's second visit came in with 41-54 frames in 0.9 s
  (Featured 41, News 44, My Apps and Options 54), the longest gap 113 ms.
  The black page itself (the owner's recording on 1.3.6) is WebKit's tiles
  (§ a-Shell); not reproduced here.
- Install to LiveContainer did nothing off Wi-Fi: it read LiveContainer's
  sources on the device first, and the device's "Not on Wi-Fi" ended the
  task. LiveContainer needs neither Wi-Fi nor LocalDevVPN to download an
  app: when the device cannot be asked, the IPA's address goes to it
  (`livecontainer://install`); the device's apps last seen are kept
  (`device-apps.json`), so the page offers it where LiveContainer is.
- Issues 34 and 39 (refresh on mobile data; the owner's automation failing
  on an iPad off Wi-Fi): a paired device is tried through LocalDevVPN off
  Wi-Fi (§ a-Shell). Whether iOS answers there is the device's.
- Issue 29 (Refresh all from a Shortcut failing at the App IDs): what only
  reads from Apple's developer services is asked again after 2 and 5 s when
  the network or the server fails (`portal.READS`); the Shortcut's Wait
  stays.
- Issue 38 (Refresh by itself's "If Network Details has any value: off
  Wi-Fi it does nothing" was not understood): the step is gone, as off
  Wi-Fi now refreshes too; Refresh by itself is the automation and Run
  Shortcut: Refresh all (docs/shortcut.md, the website, Options ›
  Shortcuts, every language).
- Issue 40 (closed; sign-in failing with "win.ani.sidestore.io: HTTP 502"):
  that server answers 502 since 2026-11-30 and was the last of the list, so
  its error replaced Apple's answer to an earlier server. Apple's answer is
  kept now, and the server is out of the list (SideStore's live list still
  brings it back if it answers again).
- Issue 41: several certificates beside the Apple ID, Install asks (above).
- Issue 42: Traditional Chinese, the page's and the website's (above).
- Issue 30 (every tunnel port timing out after pair-verify, Wi-Fi on en2):
  not reproduced, nothing in BariStore tells that device apart (the tunnel
  is dialled as the control channel that answered); closed with why and
  what to try.
- Setup refuses below iOS 27, where RemotePairing cannot pair with
  BariStore, when the version can be read (`ashell.ios_version`:
  SystemVersion.plist, else Darwin's version); an app's page says when a
  version needs a newer iOS.
- News from the user's sources, each source's news on or off; Update all.
- The website's screens are the new page's (News among them), with the
  signer, News and Traditional Chinese texts; its five buttons above the
  phone fit 390 px in Russian (they overflowed).

1.3.6 (1.3.6-alpha.1 and alpha.2 on the test branch) was released to main
by the owner (2026-12-06: "1.3.6 main'e pushla"); each item below is
untested on device as it says. Published again as 1.3.6 the same day
(1.3.6-alpha.3 on the test branch; owner: "menüler arası geçişte çok
kasıyor özellikle featured'e girerken bazen animasyon bile girmiyor ...
1.3.6 yeniden yayınla"), with the item below; a store that already had the
first 1.3.6 keeps it (updates compare versions), the install line puts the
new one in.

- Tab changes stuttered, Featured's most, and its entrance sometimes did
  not show at all (owner, on 1.3.6). Not seen in Chromium (no long task);
  seen in WebKit, the engine of a-Shell's web view (WebKitGTK 2.52 on the
  real store's page and catalog): Featured came in with 15-19 frames in
  0.9 s, up to 350 ms apart (My Apps 55). One thing at a time turned off
  showed the cause: the blurred shadow of cards and tiles (0 6px 20px),
  painted again at every frame of the entrance (with none, as in dark
  mode, 53 frames; the animation's curve, keyframes, pictures, spinners
  and the tab bar's blur changed nothing). Cards and tiles now have their
  hairline alone in light mode too: Featured 43-50 frames, at most 50-70
  ms apart; Options 38-44 frames before, 50-53 now. The look stays
  (checked side by side).

Changed in 1.3.6-alpha.2 (2026-12-06: the owner's correction on alpha.1,
issue 36), each from its cause, untested on device:

- Issue 36: LiveContainer's Diagnose said "keychain-access-groups Correct:
  No" and its guest apps lost their sign-ins. LiveContainer keeps each guest
  app's keychain in one of 128 groups (TEAM.com.kdt.livecontainer.shared,
  .1 to .127, its SharedModel's keychainAccessGroupCount), which its IPA
  comes signed with and its check asks for by name; BariStore signed every
  bundle with its profile's groups alone (a free profile's TEAM.* and
  com.apple.token). AltStore and SideStore (AltSign's ALTSigner) sign with
  the app's own groups put under the profile's team; now so here, after
  the profile's (an app's default group stays as 1.3.5 signed it), those
  the profile allows (`bundle._with_own_keychain_groups`, the signature
  read before it is signed again, `Ipa.signed_entitlements`). Checked by
  signing LiveContainer's IPA here and running its check's logic on the
  result (130 groups; Yes for LiveContainer and its LiveProcess). Reading a
  compressed main binary's signature costs about a second for YouTube's
  189 MB one.
- The top of a view at tab changes, again (owner, on alpha.1: BariStore's
  logo, the title and the rest of the top broke on the other tabs too once
  Featured did): a picture's 30 s wait (`loadPic`, for one that never
  answers) stayed after the picture answered, and kept it, its tile and the
  view it was in for 30 s after the view was left: every tile of a long
  Featured (about 16,000 nodes a visit in Chromium with real-sized icons,
  freed 30 s later), piling up at each return. With a source's big icons
  shrunk by the page (a-Shell mini), the CPU 4 times slower, Featured's
  return took 3.6 s and Options and My Apps after it 1.3-1.7 s; now 0.5-0.6
  s each, the nodes the same at every visit. The wait ends when the picture
  answers.

Changed in 1.3.6-alpha.1 (2026-12-06: the owner's notes on 1.3.5, a
user's IPA), each from its cause, untested on device:

- A YouTube IPA (a user's YouTubePlus 5.2b4; 1.3.3's log: "install
  failed: APIInternalError Failed to unarchive journal entry data from
  /var/installd/Library/MobileInstallation/Journal/…") that AltStore and
  SideStore install. It has only Payload/, so 1.3.4-alpha.2's cause was not
  its cause: its SC_Info/Manifest.plist names the .sinf files of five
  extensions its maker took out. AltStore and SideStore take those names
  out before they sign (ResignAppOperation,
  removeMissingAppExtensionReferences); now so here, for every bundle and
  for the extensions Remove extensions takes out. Checked by signing that
  IPA here (Frameworks' and the app's .sinf kept); installd's answer is the
  device's.
- The top of a view (title, search field) came in late at tab changes,
  rarely, and stayed so until a-Shell was left and opened again (owner, on
  1.3.5): once Featured was scrolled far, every app scrolled through was
  drawn again at each return to it and each redraw, and the view's entrance
  waited (Chromium, 800 apps, the CPU 6 times slower: 2.2 s, now 0.17 s;
  a-Shell's reload as it comes back in front started it over). A tab change
  now starts Featured from its first batch, as it starts at its top. Also: a
  slide to another tab while the search field had the focus left the old
  view drawn (a slide is no tap, and `render` leaves a view whose field has
  the focus); the field lets go at a tab change now.
- A white page after a-Shell was in the background, until it was left and
  opened again (owner, on 1.3.5): coming back in front, a-Shell reloads the
  page at once, and the listener iOS took was made again two checks later
  (3-6 s); a page whose process iOS ended meanwhile had nothing to show and
  nothing asked for it again. Reproduced with Chromium and the real server
  (its process stopped, its listener closed, the page's process ended, the
  reload at the return): white, never opened again. Now one miss after a
  stop makes the listener again, and a page that was there when a-Shell
  was stopped (it asked for something after it was last left: the page's
  pagehide beacon says so) and asks nothing until the next check is opened
  again with `internalbrowser` (`Web.watch`). A page that lived on and
  a-Shell's terminal are left as they are (checked the same way).

1.3.5 (1.3.5-alpha.1 on the test branch) was tried by the owner on their
device and released to main as verified (2026-12-06: "1.3.5 alpha.1'i
yayınla main'e ... verified"). What came from other users' devices (the fat
dylibs, a big source, en2) is as each item says. The LiveContainer work that
followed it on the test branch (1.4.0-alpha.1 to alpha.3, its last commit
042c91f) was cancelled by the owner (2026-12-06: it did not come out as they
expected) and taken off the branch.

Changed in 1.3.5-alpha.1 (2026-12-05: issues 29-31, a user's message about
big sources, the owner seeing one-app sources lag):

- Issue 31: "this IPA contains a 32-bit binary" for WeChat's
  libsubstrate.dylib, a fat binary with an armv7 slice beside its arm64 one.
  SideStore installs it. Now a fat binary's 32-bit slices are left out (as
  `lipo -remove` does); an IPA with no 64-bit code is still refused.
  Checked with a fat dylib LLVM built. Issue 32 (YouTube's
  libundirect.dylib with armv7 and armv7s slices, on 1.3.4) is the same.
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
  one (a user's YouTube IPA with only Payload/ failed so too: its cause is
  in 1.3.6-alpha.1).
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
