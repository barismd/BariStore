//! App backup & restore; pure logic in `src/backup.rs`, device I/O in `app.rs`.
//! Layout `state::path("backups")/<bundle_id>/`: `manifest.json`, `Installed`,
//! `data/Documents`, `data/Library`, optional `app/`. `Documents`+`Library`
//! only; skip hidden/`Documents/Inbox`; no keychain/app-groups/iCloud/tmp.
//! `prune_files`/`clear_cache`/`clear_ipas`/`reset` skip `backups`.

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::path::{Component, Path, PathBuf};

/// Bumped when the on-disk layout changes; a restore refuses newer.
pub const FORMAT_VERSION: u32 = 1;
/// Data roots backed up under `data/`. `tmp`, `keychain`, app groups, etc. not.
pub const DATA_ROOTS: [&str; 2] = ["Documents", "Library"];
/// Skipped inside `Documents` (as SideStore).
pub const INBOX: &str = "Inbox";
/// manifest file name.
pub const MANIFEST: &str = "manifest.json";
/// `Installed` snapshot file name.
pub const INSTALLED_SNAPSHOT: &str = "installed.json.entry";
/// subdir for copied app data.
pub const DATA_DIR: &str = "data";
/// subdir for app-related extras (app IPA, custom icon) when chosen.
pub const APP_DIR: &str = "app";
/// max retry attempts for a locked/busy AFC operation before skipping.
pub const MAX_LOCKED_RETRIES: u32 = 3;
/// `state::path("backups")`.
pub fn backups_dir(home: &Path) -> PathBuf {
    home.join("backups")
}

// --- safe paths -------------------------------------------------------------

/// A single path component is safe: not empty, not `.`/`..`, no separators,
/// no NUL. Hidden (`.name`) is allowed here; filtered separately.
pub fn safe_component(name: &str) -> bool {
    !name.is_empty() && name != "." && name != ".."
        && !name.contains('/') && !name.contains('\\') && !name.contains('\0')
        && !name.starts_with('/')
}

/// A remote/local-relative path is safe: no absolute, no `..`, no prefix,
/// no `.` root escapes; every component `safe_component`. Empty -> "".
pub fn safe_relative(rel: &str) -> Result<PathBuf, String> {
    if rel.is_empty() {
        return Ok(PathBuf::new());
    }
    // POSIX-style remote paths use '/'; reject Windows separators/absolutes
    let normalized = rel.replace('\\', "/");
    if normalized.starts_with('/') || normalized.starts_with("//") || normalized.contains('\0') {
        return Err(format!("unsafe path {rel:?}"));
    }
    // drive-letter absolute (C:/…) or scheme
    if normalized.len() >= 2 && normalized.as_bytes()[1] == b':' {
        return Err(format!("unsafe path {rel:?}"));
    }
    let mut out = PathBuf::new();
    for part in normalized.split('/') {
        if part.is_empty() || part == "." {
            continue;
        }
        if part == ".." {
            return Err(format!("unsafe path {rel:?}: escapes root"));
        }
        if !safe_component(part) {
            return Err(format!("unsafe path {rel:?}"));
        }
        out.push(part);
    }
    Ok(out)
}

/// `root.join(safe_relative(rel))`, verifying the result stays under `root`
/// (no `..`, no absolute, no symlink resolution here — links are skipped on
/// copy; this is pure path safety).
pub fn safe_join(root: &Path, rel: &str) -> Result<PathBuf, String> {
    let rel = safe_relative(rel)?;
    let joined = root.join(&rel);
    // pure check (not canonicalizing on disk): no component escapes
    for c in rel.components() {
        if matches!(c, Component::ParentDir | Component::RootDir | Component::Prefix(_)) {
            return Err(format!("unsafe path {rel:?}: escapes root"));
        }
    }
    Ok(joined)
}

// --- filters ----------------------------------------------------------------

/// A name is hidden if its first char is `.`. (`.`/`..` handled by caller.)
pub fn is_hidden(name: &str) -> bool {
    name.starts_with('.')
}

/// `Documents/Inbox` (and inside it) is skipped, as SideStore. `rel` is
/// root-relative with `/`, rooted at the data root name (`Documents/…`).
pub fn is_inbox(rel: &str) -> bool {
    let rel = rel.trim_matches('/');
    rel == format!("Documents/{INBOX}") || rel.starts_with(&format!("Documents/{INBOX}/"))
        || rel == INBOX || rel.starts_with(&format!("{INBOX}/"))
}

// --- SHA-256 ----------------------------------------------------------------

/// Streams a local file in pieces; (size, hex SHA-256). Never whole in memory.
pub fn sha256_file(path: &Path) -> Result<(u64, String), String> {
    use std::io::Read;
    let mut f = std::fs::File::open(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 256 * 1024];
    let mut size: u64 = 0;
    loop {
        let n = f.read(&mut buf).map_err(|e| e.to_string())?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
        size += n as u64;
    }
    Ok((size, hex::encode(h.finalize())))
}

// --- manifest ---------------------------------------------------------------

/// One backed-up file. `path` is `/`-separated, relative to `data/`.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct FileEntry {
    pub path: String,
    pub size: u64,
    pub sha256: String,
}

/// What was not copied, and why (locked/non-copyable/symlink/hidden/inbox…).
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Skipped {
    pub path: String,
    pub reason: String,
}

/// `manifest.json`. `Installed` is snapshotted separately verbatim in
/// `installed.json.entry` (source of truth `src/install.rs`); not duplicated.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Manifest {
    pub format_version: u32,
    pub bundle_id: String,
    pub original_id: String,
    pub name: String,
    pub app_version: String,
    pub team: String,
    pub kind: String,
    /// unix seconds
    pub created_at: u64,
    pub total_bytes: u64,
    pub file_count: u64,
    /// data roots copied (`Documents`, `Library`)
    pub roots: Vec<String>,
    /// per-file `{path,size,sha256}` under `data/`
    pub files: Vec<FileEntry>,
    /// skipped entries + reasons
    pub skipped: Vec<Skipped>,
    /// counts of skipped hidden / `Documents/Inbox`
    pub skipped_hidden: u64,
    pub skipped_inbox: u64,
    pub app_groups_not_included: bool,
    pub keychain_not_included: bool,
    pub hidden_skipped: bool,
    pub app_binary_not_included: bool,
    /// `Installed` snapshot present (`installed.json.entry`)
    pub installed_snapshot: bool,
    /// app IPA included under `app/`, and where
    pub app_ipa_included: bool,
    #[serde(default)]
    pub app_ipa_path: Option<String>,
    /// custom icon copied under `app/`, and its file name
    #[serde(default)]
    pub custom_icon_included: bool,
    #[serde(default)]
    pub custom_icon_name: Option<String>,
}

impl Manifest {
    /// Honest flags always set.
    pub fn new(bundle_id: &str, original_id: &str, name: &str, app_version: &str, team: &str, kind: &str, created_at: u64)
        -> Manifest
    {
        Manifest {
            format_version: FORMAT_VERSION, bundle_id: bundle_id.into(), original_id: original_id.into(),
            name: name.into(), app_version: app_version.into(), team: team.into(), kind: kind.into(), created_at,
            total_bytes: 0, file_count: 0, roots: DATA_ROOTS.iter().map(|s| s.to_string()).collect(),
            files: Vec::new(), skipped: Vec::new(), skipped_hidden: 0, skipped_inbox: 0,
            app_groups_not_included: true, keychain_not_included: true, hidden_skipped: true,
            app_binary_not_included: true, installed_snapshot: false, app_ipa_included: false, app_ipa_path: None,
            custom_icon_included: false, custom_icon_name: None,
        }
    }
}

/// Serializes a manifest to JSON.
pub fn manifest_json(m: &Manifest) -> Result<Vec<u8>, String> {
    serde_json::to_vec_pretty(m).map_err(|e| e.to_string())
}

/// Parses + validates a manifest; refuses newer `format_version`.
pub fn read_manifest(bytes: &[u8]) -> Result<Manifest, String> {
    let m: Manifest = serde_json::from_slice(bytes).map_err(|e| format!("manifest: {e}"))?;
    if m.format_version > FORMAT_VERSION {
        return Err(format!("backup format {} is newer than supported {FORMAT_VERSION}", m.format_version));
    }
    Ok(m)
}

/// `Installed` snapshot, verbatim. Source of truth `src/install.rs`.
pub fn snapshot_installed(entry: &crate::install::Installed) -> Result<Vec<u8>, String> {
    serde_json::to_vec_pretty(entry).map_err(|e| e.to_string())
}

/// Reads + validates a saved `Installed` snapshot.
pub fn read_installed_snapshot(bytes: &[u8]) -> Result<crate::install::Installed, String> {
    serde_json::from_slice(bytes).map_err(|e| format!("installed snapshot: {e}"))
}

// --- atomic temp + rename ---------------------------------------------------

/// Writes `write` into `tmp`, then atomically moves `tmp` -> `final_dir`.
/// A good existing `final_dir` is moved aside and restored if the rename
/// fails; on any error `tmp` is removed and `final_dir` is untouched. The
/// caller writes `manifest.json` + data into `tmp` first. (A directory
/// rename isn't atomic-swap on all filesystems; this never *loses* a good
/// backup — worst case a `.old-*` sibling is left for cleanup.)
pub fn commit_backup(tmp: &Path, final_dir: &Path) -> Result<(), String> {
    let parent = final_dir.parent().ok_or("backup has no parent")?;
    crate::rootshell::files::make_dirs(parent).map_err(|e| e.to_string())?;
    let id = tmp.file_name().and_then(|n| n.to_str()).unwrap_or("tmp").to_string();
    let old = parent.join(format!(".old-{id}"));
    let had_final = final_dir.exists();
    if had_final {
        let _ = std::fs::remove_dir_all(&old);
        if let Err(e) = crate::rootshell::files::replace(final_dir, &old) {
            let _ = std::fs::remove_dir_all(tmp); // don't leave temp; final untouched
            return Err(format!("cannot set aside previous backup: {e}"));
        }
    }
    match crate::rootshell::files::replace(tmp, final_dir) {
        Ok(()) => {
            if had_final {
                let _ = std::fs::remove_dir_all(&old);
            }
            Ok(())
        }
        Err(e) => {
            let _ = std::fs::remove_dir_all(tmp);
            if had_final {
                let _ = crate::rootshell::files::replace(&old, final_dir);
            }
            Err(format!("cannot move backup into place: {e}"))
        }
    }
}

/// Verifies a backup directory: `manifest.json` readable, `format_version`
/// ok, and every listed file exists with matching size + SHA-256; snapshot
/// present when `installed_snapshot`. "refuse incomplete backups".
pub fn verify_backup(dir: &Path) -> Result<Manifest, String> {
    let manifest = read_manifest(&std::fs::read(dir.join(MANIFEST)).map_err(|e| format!("manifest: {e}"))?)?;
    if manifest.installed_snapshot && !dir.join(INSTALLED_SNAPSHOT).is_file() {
        return Err("incomplete backup: missing Installed snapshot".into());
    }
    let data = dir.join(DATA_DIR);
    for f in &manifest.files {
        let p = safe_join(&data, &f.path)?;
        let (size, sha) = sha256_file(&p).map_err(|e| format!("{}: {e}", f.path))?;
        if size != f.size {
            return Err(format!("{}: size {} != manifest {}", f.path, size, f.size));
        }
        if sha != f.sha256 {
            return Err(format!("{}: sha256 mismatch", f.path));
        }
    }
    Ok(manifest)
}

// --- merge vs clean ---------------------------------------------------------

/// Restore semantics. **Merge** default; **Clean** destructive + confirmed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RestoreMode {
    /// write backed-up files over current; don't delete unknown current files
    Merge,
    /// clear `Documents`/`Library` backed-up roots first (REMOVE_PATH_AND_
    /// CONTENTS), then write; requires confirmation at the app layer
    Clean,
}

// --- skipNonCopyable + locked retry -----------------------------------------

/// `skipNonCopyable`-style: a non-copyable/locked/unreadable file is skipped
/// and reported, not fatal. AFC `OBJECT_BUSY`/`PERM_DENIED`/`OBJECT_IS_DIR`/
/// `IO_ERROR`/`READ_ERROR` + local read errors. `OBJECT_NOT_FOUND` handled
/// separately (already gone -> nothing to copy).
pub fn is_noncopyable(err: &str) -> bool {
    let e = err.to_ascii_uppercase();
    e.contains("AFC ERROR 17") // OBJECT_BUSY
        || e.contains("AFC ERROR 16") // OBJECT_EXISTS
        || e.contains("AFC ERROR 10") // PERM_DENIED
        || e.contains("AFC ERROR 9") // OBJECT_IS_DIR
        || e.contains("AFC ERROR 20") // IO_ERROR
        || e.contains("AFC ERROR 4") // READ_ERROR
        || e.contains("PERMISSION") || e.contains("DENIED") || e.contains("LOCKED") || e.contains("BUSY")
}

/// Retry a locked/busy operation up to `MAX_LOCKED_RETRIES`. `attempt` 0-based.
pub fn should_retry_locked(err: &str, attempt: u32) -> bool {
    is_noncopyable(err) && attempt + 1 < MAX_LOCKED_RETRIES
}

// --- list backups -----------------------------------------------------------

/// Summary of a backup directory for listing.
#[derive(Clone, Debug, Serialize)]
pub struct BackupInfo {
    pub bundle_id: String,
    pub name: String,
    pub app_version: String,
    pub created_at: u64,
    pub total_bytes: u64,
    pub file_count: u64,
    pub path: String,
    pub restorable: bool,
    /// app IPA for restore-with-reinstall present under `app/`
    pub app_ipa_included: bool,
    /// path within backup to app IPA
    pub app_ipa_path: Option<String>,
    /// app on device not required for managing backups
    pub app_ipa_on_disk: bool,
}

/// Lists `backups/<bundle_id>/` directories with readable manifests.
pub fn list_backups(home: &Path) -> Vec<BackupInfo> {
    let dir = backups_dir(home);
    let mut out = Vec::new();
    // multiple backups per app: backups/<app>/<backup_id>/; tolerate legacy backups/<app>/
    let mut backup_dirs: Vec<std::path::PathBuf> = Vec::new();
    let Ok(apps) = std::fs::read_dir(&dir) else { return out };
    for app in apps.flatten() {
        let p = app.path();
        let name = app.file_name().to_string_lossy().into_owned();
        if !p.is_dir() || name.starts_with('.') { continue; }
        if p.join(MANIFEST).is_file() { backup_dirs.push(p.clone()); } // legacy single
        if let Ok(rd) = std::fs::read_dir(&p) {
            for b in rd.flatten() {
                let bp = b.path();
                if bp.is_dir() && !b.file_name().to_string_lossy().starts_with('.') && bp.join(MANIFEST).is_file() {
                    backup_dirs.push(bp);
                }
            }
        }
    }
    for p in backup_dirs {
        let Ok(manifest) = std::fs::read(p.join(MANIFEST)).ok().and_then(|b| read_manifest(&b).ok()).ok_or(()) else { continue };
        out.push(BackupInfo {
            bundle_id: manifest.bundle_id.clone(), name: manifest.name.clone(), app_version: manifest.app_version.clone(),
            created_at: manifest.created_at, total_bytes: manifest.total_bytes, file_count: manifest.file_count,
            path: p.to_string_lossy().into_owned(), restorable: verify_backup(&p).is_ok(),
            app_ipa_included: manifest.app_ipa_included,
            app_ipa_path: manifest.app_ipa_path.clone(),
            app_ipa_on_disk: manifest.app_ipa_included
                && manifest.app_ipa_path.as_ref().is_some_and(|rel| p.join(rel).is_file()),
        });
    }
    out.sort_by_key(|b| std::cmp::Reverse(b.created_at));
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn safe_component_rejects_escape() {
        assert!(safe_component("file.txt"));
        assert!(safe_component(".hidden"));
        assert!(!safe_component(""));
        assert!(!safe_component("."));
        assert!(!safe_component(".."));
        assert!(!safe_component("a/b"));
        assert!(!safe_component("a\\b"));
        assert!(!safe_component("a\0b"));
        assert!(!safe_component("/abs"));
    }

    #[test]
    fn safe_relative_rejects_escape_and_absolute() {
        assert_eq!(safe_relative("Documents/x.txt").unwrap(), PathBuf::from("Documents/x.txt"));
        assert_eq!(safe_relative("a//b/./c").unwrap(), PathBuf::from("a/b/c"));
        assert_eq!(safe_relative("").unwrap(), PathBuf::new());
        assert!(safe_relative("..").is_err());
        assert!(safe_relative("a/../b").is_err());
        assert!(safe_relative("a/../../b").is_err());
        assert!(safe_relative("/etc/passwd").is_err());
        assert!(safe_relative("//etc").is_err());
        assert!(safe_relative("C:/x").is_err());
        assert!(safe_relative("a\\..\\b").is_err());
        assert!(safe_relative("a\0b").is_err());
    }

    #[test]
    fn safe_join_stays_under_root() {
        let root = Path::new("/tmp/root");
        assert_eq!(safe_join(root, "Documents/x").unwrap(), PathBuf::from("/tmp/root/Documents/x"));
        assert!(safe_join(root, "../x").is_err());
        assert!(safe_join(root, "Documents/../../x").is_err());
        assert!(safe_join(root, "/etc").is_err());
        assert!(safe_join(root, "a\\..\\x").is_err());
    }

    #[test]
    fn hidden_and_inbox_filter() {
        assert!(is_hidden(".DS_Store"));
        assert!(is_hidden(".git"));
        assert!(!is_hidden("file.txt"));
        assert!(!is_hidden("a.b"));
        assert!(is_inbox("Documents/Inbox"));
        assert!(is_inbox("Documents/Inbox/x"));
        assert!(!is_inbox("Documents/Inboxx"));
        assert!(!is_inbox("Documents/Sub/Inbox"));
    }

    #[test]
    fn sha256_file_streams() {
        let dir = crate::state::scratch("bs-sha");
        crate::rootshell::files::make_dirs(&dir).unwrap();
        let p = dir.join("f");
        let data: Vec<u8> = (0..1_000_003u32).map(|i| (i * 7) as u8).collect();
        std::fs::write(&p, &data).unwrap();
                let (size, sha) = sha256_file(&p).unwrap();
        assert_eq!(size, data.len() as u64);
        // known-answer: independent sha2 crate over the same bytes
        let mut h = sha2::Sha256::new(); sha2::Digest::update(&mut h, &data);
        assert_eq!(sha, hex::encode(sha2::Digest::finalize(h)));
        assert_eq!(sha.len(), 64);
        let _ = std::fs::remove_dir_all(&dir);
    }

    fn tmpdir(tag: &str) -> PathBuf {
        let d = crate::state::scratch(&format!("bs-backup-{tag}"));
        let _ = std::fs::remove_dir_all(&d);
        crate::rootshell::files::make_dirs(&d).unwrap();
        d
    }

    #[test]
    fn manifest_roundtrip_and_format_version() {
        let mut m = Manifest::new("com.x", "com.x", "X", "1.0", "TEAM", "", 123);
        m.files.push(FileEntry { path: "Documents/a".into(), size: 3, sha256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad".to_string() });
        m.total_bytes = 3;
        m.file_count = 1;
        let bytes = manifest_json(&m).unwrap();
        let back = read_manifest(&bytes).unwrap();
        assert_eq!(back.bundle_id, "com.x");
        assert!(back.keychain_not_included && back.app_groups_not_included && back.app_binary_not_included);
        assert_eq!(back.files[0].sha256, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        // newer format refused
        let bad = String::from_utf8(bytes).unwrap().replace("\"format_version\": 1", "\"format_version\": 999");
        assert!(read_manifest(bad.as_bytes()).is_err());
    }

    #[test]
    fn commit_backup_atomic_and_keeps_good_on_failure() {
        let home = tmpdir("commit");
        let final_dir = home.join("com.x");
        // first good backup
        let tmp1 = home.join(".tmp-1");
        crate::rootshell::files::make_dirs(&tmp1.join(DATA_DIR)).unwrap();
        std::fs::write(tmp1.join(MANIFEST), b"{}").unwrap();
        commit_backup(&tmp1, &final_dir).unwrap();
        assert!(final_dir.join(MANIFEST).is_file());
        assert!(!tmp1.exists());
        // rebuild into temp then commit replaces
        let tmp2 = home.join(".tmp-2");
        crate::rootshell::files::make_dirs(&tmp2).unwrap();
        std::fs::write(tmp2.join(MANIFEST), b"{\"v\":2}").unwrap();
        commit_backup(&tmp2, &final_dir).unwrap();
        assert_eq!(std::fs::read(final_dir.join(MANIFEST)).unwrap(), b"{\"v\":2}");
        // a failed rebuild (empty temp dir committed would lose data) — simulate rename failure
        let tmp3 = home.join(".tmp-3");
        crate::rootshell::files::make_dirs(&tmp3).unwrap();
        // make rename(tmp3, final) fail by removing tmp3 after create? rename of missing src:
        std::fs::remove_dir(&tmp3).unwrap();
        let res = commit_backup(&tmp3, &final_dir);
        assert!(res.is_err());
        // good backup still there
        assert_eq!(std::fs::read(final_dir.join(MANIFEST)).unwrap(), b"{\"v\":2}");
        let _ = std::fs::remove_dir_all(&home);
    }

    #[test]
    fn verify_backup_checks_hashes_and_completeness() {
        let home = tmpdir("verify");
        let bdir = home.join("com.x");
        let data = bdir.join(DATA_DIR);
        crate::rootshell::files::make_dirs(&data.join("Documents")).unwrap();
        std::fs::write(data.join("Documents/a.txt"), b"abc").unwrap();
        let mut m = Manifest::new("com.x", "com.x", "X", "1", "T", "", 1);
        m.files.push(FileEntry { path: "Documents/a.txt".into(), size: 3, sha256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad".to_string() });
        m.total_bytes = 3;
        m.file_count = 1;
        std::fs::write(bdir.join(MANIFEST), manifest_json(&m).unwrap()).unwrap();
        assert!(verify_backup(&bdir).is_ok());
        // tamper
        std::fs::write(data.join("Documents/a.txt"), b"abd").unwrap();
        assert!(verify_backup(&bdir).is_err());
        let _ = std::fs::remove_dir_all(&home);
    }

    #[test]
    fn installed_snapshot_roundtrip() {
        let e = crate::install::Installed { bundle_id: "com.x.T".into(), original_id: "com.x".into(),
            name: "X".into(), team: "T".into(), ..Default::default() };
        let bytes = snapshot_installed(&e).unwrap();
        let back = read_installed_snapshot(&bytes).unwrap();
        assert_eq!(back.bundle_id, "com.x.T");
        assert_eq!(back.original_id, "com.x");
        assert_eq!(back.team, "T");
    }

    #[test]
    fn locked_retry_policy() {
        assert!(is_noncopyable("AFC error 17 (operation 0xF)")); // OBJECT_BUSY
        assert!(is_noncopyable("AFC error 10")); // PERM_DENIED
        assert!(is_noncopyable("AFC error 16")); // OBJECT_EXISTS
        assert!(!is_noncopyable("AFC error 8")); // OBJECT_NOT_FOUND handled separately
        assert!(should_retry_locked("AFC error 17", 0));
        assert!(should_retry_locked("AFC error 17", 1));
        assert!(!should_retry_locked("AFC error 17", 2)); // MAX_LOCKED_RETRIES=3
        assert!(!should_retry_locked("AFC error 8", 0));
    }
}

/// Pulls one data root (`Documents`/`Library`) from the app container into
/// `dest_root`, filtered (hidden + `Documents/Inbox` skipped, not counted as
/// "copied"), symlinks not followed, non-copyable recorded. Returns per-file
/// `{path,size,sha256}` (paths `root_name/…`, `/`-sep) + skipped + counts.
/// `afc` is house_arrest rooted at the app container; `remote` e.g.
/// `/Documents`. Streams; never whole-app in memory.
pub async fn pull_root(afc: &mut crate::device::services::Afc, remote: &str, dest_root: &std::path::Path,
                       root_name: &str, progress: &mut (dyn FnMut(u64) + Send))
    -> Result<PulledRoot, String>
{
    use std::sync::atomic::{AtomicU64, Ordering};
    let hidden = AtomicU64::new(0);
    let inbox = AtomicU64::new(0);
    let remote_root = remote.trim_end_matches('/');
    let filter = |rel: &str| -> bool {
        // hidden component anywhere -> skip + count
        if rel.split('/').any(is_hidden) {
            hidden.fetch_add(1, Ordering::Relaxed);
            return false;
        }
        let full = format!("{root_name}/{rel}");
        if is_inbox(&full) {
            inbox.fetch_add(1, Ordering::Relaxed);
            return false;
        }
        true
    };
    // pull raw+filtered; safe-name/symlink policy
    let mut fetched = dest_root.to_path_buf();
    fetched.push(root_name);
    let stats = afc.pull_tree(remote_root, &fetched, &filter, progress).await?;
    // scan what landed; compute SHA-256 + size per file
    let mut files = Vec::new();
    let mut total_bytes = 0u64;
    let mut scan = vec![(fetched.clone(), String::new())];
    while let Some((dir, rel)) = scan.pop() {
        let Ok(rd) = std::fs::read_dir(&dir) else { continue };
        for e in rd.flatten() {
            let name = e.file_name().to_string_lossy().into_owned();
            let rel_child = if rel.is_empty() { name.clone() } else { format!("{rel}/{name}") };
            let path = e.path();
            let meta = match std::fs::symlink_metadata(&path) {
                Ok(m) => m,
                Err(_) => continue,
            };
            if meta.file_type().is_symlink() {
                continue;
            }
            if meta.is_dir() {
                scan.push((path, rel_child));
            } else if meta.is_file() {
                let (size, sha256) = sha256_file(&path)?;
                total_bytes += size;
                files.push(FileEntry { path: format!("{root_name}/{rel_child}"), size, sha256 });
            }
        }
    }
    files.sort_by(|a, b| a.path.cmp(&b.path));
    let skipped: Vec<Skipped> = stats.skipped.into_iter().map(|s| {
        Skipped { path: format!("{root_name}/{}", s.path), reason: s.reason }
    }).collect();
    Ok(PulledRoot { files, total_bytes, skipped, skipped_hidden: hidden.load(Ordering::Relaxed), skipped_inbox: inbox.load(Ordering::Relaxed) })
}

/// Result of `pull_root`.
#[derive(Clone, Debug, Default)]
pub struct PulledRoot {
    pub files: Vec<FileEntry>,
    pub total_bytes: u64,
    pub skipped: Vec<Skipped>,
    pub skipped_hidden: u64,
    pub skipped_inbox: u64,
}

/// Export a backup directory as `.zip`. `commit`-safe temp+rename for `out`.
pub fn export_zip(backup_dir: &Path, out: &Path) -> Result<u64, String> {
    verify_backup(backup_dir)?; // refuse incomplete
    if let Some(parent) = out.parent() {
        crate::rootshell::files::make_dirs(parent).map_err(|e| e.to_string())?;
    }
    let tmp = out.with_extension("zip.tmp");
    {
        let file = std::fs::File::create(&tmp).map_err(|e| e.to_string())?;
        let mut zip = zip::ZipWriter::new(file);
        let opts = zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
        // walk; never follow symlinks; safe names
        let mut stack = vec![(backup_dir.to_path_buf(), String::new())];
        while let Some((dir, rel)) = stack.pop() {
            let Ok(rd) = std::fs::read_dir(&dir) else { continue };
            for e in rd.flatten() {
                let name = e.file_name().to_string_lossy().into_owned();
                if !safe_component(&name) { continue; }
                let rel_child = if rel.is_empty() { name.clone() } else { format!("{rel}/{name}") };
                let path = e.path();
                let meta = match std::fs::symlink_metadata(&path) { Ok(m) => m, Err(_) => continue };
                if meta.file_type().is_symlink() { continue; }
                if meta.is_dir() {
                    zip.add_directory(format!("{rel_child}/"), opts).map_err(|e| e.to_string())?;
                    stack.push((path, rel_child));
                } else if meta.is_file() {
                    zip.start_file(rel_child.clone(), opts).map_err(|e| e.to_string())?;
                    let data = std::fs::read(&path).map_err(|e| e.to_string())?;
                    std::io::Write::write_all(&mut zip, &data).map_err(|e| e.to_string())?;
                }
            }
        }
        zip.finish().map_err(|e| e.to_string())?;
    }
    let size = std::fs::metadata(&tmp).map(|m| m.len()).unwrap_or(0);
    crate::rootshell::files::replace(&tmp, out).map_err(|e| e.to_string())?;
    Ok(size)
}

/// Import `.zip` into `dest_dir`. Safe extraction; then `verify_backup`.
pub fn import_zip(zip_path: &Path, dest_dir: &Path) -> Result<Manifest, String> {
    let file = std::fs::File::open(zip_path).map_err(|e| e.to_string())?;
    let mut archive = zip::ZipArchive::new(std::io::BufReader::new(file)).map_err(|e| format!("not a backup zip: {e}"))?;
    crate::rootshell::files::make_dirs(dest_dir).map_err(|e| e.to_string())?;
    for i in 0..archive.len() {
        let mut entry = archive.by_index(i).map_err(|e| e.to_string())?;
        let raw = entry.name().replace('\\', "/");
        let trimmed = raw.trim_end_matches('/');
        let safe = safe_relative(trimmed)?; // rejects .. / absolute / escape
        let out = dest_dir.join(&safe);
        // never write outside dest
        if !out.starts_with(dest_dir) { return Err(format!("unsafe zip entry {raw:?}")); }
        if entry.is_dir() || raw.ends_with('/') {
            crate::rootshell::files::make_dirs(&out).map_err(|e| e.to_string())?;
            continue;
        }
        // no symlinks in our backups; reject if zip says so
        if entry.unix_mode().map(|m| (m & 0o170000) == 0o120000).unwrap_or(false) {
            return Err(format!("unsafe zip symlink {raw:?}"));
        }
        if let Some(parent) = out.parent() { crate::rootshell::files::make_dirs(parent).map_err(|e| e.to_string())?; }
        let mut outfile = std::fs::File::create(&out).map_err(|e| e.to_string())?;
        std::io::copy(&mut entry, &mut outfile).map_err(|e| e.to_string())?;
    }
    verify_backup(dest_dir)
}
