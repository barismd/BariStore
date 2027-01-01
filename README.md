# BariStore's source

`apps.json` is BariStore's AltSource (AltStore and SideStore format):

```
https://raw.githubusercontent.com/barismd/BariStore/altsource/apps.json
```

BariStore reads it first, as it reads any source: LiveContainer (and the
copies BariStore makes of it), LiveContainer + SideStore, SideStore,
AltStore Classic and the open-source apps that have no source of their own,
each from its developers' own releases, stable and nightly; and BariStore's
news. Apps with a source of their own are offered through that source
(BariStore's default sources), not here.

- `config.json`: the source, its apps (where each one's releases are) and its
  news, each story in BariStore's languages too (`localized`).
  `plain` beside a repository names a version without the tag's "v", as the IPA
  does: AltStore and SideStore refuse the app otherwise.
- `build.py`: makes `apps.json` from it (`GITHUB_TOKEN=… python3 build.py`).
  What cannot be asked, and a release without its IPA (a nightly being replaced),
  keeps what `apps.json` had.
- `.github/workflows/altsource.yml`: runs it every 30 minutes (subject to scheduler delays) (from main) and when
  this branch changes.

Beside an app, `baristore` says what BariStore keeps it as: its key in the
catalog, its identifier where one source cannot list two apps under one
(LiveContainer + SideStore is LiveContainer), the LiveContainer copy it is
made into; beside a version, a warning; beside a story, the other apps it is
about. Other stores ignore them.
