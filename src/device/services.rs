//! Lockdown-style services reached through RSD ("*.shim.remote"): u32 BE
//! length + XML plist, opened with the RSDCheckin exchange. On top: AFC,
//! installation_proxy, house_arrest and lockdown GetValue.

use plist::{Dictionary, Value};
use super::session::Session;
use super::tcp::TcpConn;

pub const LOCKDOWN: &[&str] = &["com.apple.mobile.lockdown.remote.trusted", "com.apple.mobile.lockdown.remote.untrusted"];
pub const AFC: &[&str] = &["com.apple.afc.shim.remote"];
pub const INSTALL: &[&str] = &["com.apple.mobile.installation_proxy.shim.remote"];
pub const HOUSE_ARREST: &[&str] = &["com.apple.mobile.house_arrest.shim.remote"];
pub const MISAGENT: &[&str] = &["com.apple.misagent.shim.remote"];

fn io(e: std::io::Error) -> String {
    e.to_string()
}

pub struct ServiceConn {
    conn: TcpConn,
}

impl ServiceConn {
    pub async fn open(session: &Session, names: &[&str]) -> Result<ServiceConn, String> {
        let conn = session.connect(names).await?;
        let mut s = ServiceConn { conn };
        let mut checkin = Dictionary::new();
        checkin.insert("Label".into(), Value::String("BariStore".into()));
        checkin.insert("ProtocolVersion".into(), Value::String("2".into()));
        checkin.insert("Request".into(), Value::String("RSDCheckin".into()));
        s.send(&checkin).await?;
        let first = s.recv().await?;
        if first.get("Request").and_then(Value::as_string) != Some("RSDCheckin") {
            return Err(format!("unexpected RSDCheckin answer: {first:?}"));
        }
        let second = s.recv().await?;
        if let Some(e) = second.get("Error") {
            return Err(format!("the device refused {}: {e:?}", names[0]));
        }
        if second.get("Request").and_then(Value::as_string) != Some("StartService") {
            return Err(format!("unexpected StartService answer: {second:?}"));
        }
        Ok(s)
    }

    pub async fn send(&mut self, value: &Dictionary) -> Result<(), String> {
        let mut body = Vec::new();
        plist::to_writer_xml(&mut body, &Value::Dictionary(value.clone())).map_err(|e| e.to_string())?;
        let mut frame = (body.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&body);
        self.conn.write_all(&frame).await.map_err(io)
    }

    pub async fn recv(&mut self) -> Result<Dictionary, String> {
        let head = self.conn.read_exact(4).await.map_err(io)?;
        let len = u32::from_be_bytes(head.try_into().unwrap()) as usize;
        if len == 0 || len > 64 << 20 {
            return Err(format!("bad plist length {len}"));
        }
        let body = self.conn.read_exact(len).await.map_err(io)?;
        plist::from_bytes::<Value>(&body)
            .map_err(|e| e.to_string())?
            .into_dictionary()
            .ok_or_else(|| "service answered with a non-dictionary".into())
    }

    pub async fn request(&mut self, value: &Dictionary) -> Result<Dictionary, String> {
        self.send(value).await?;
        self.recv().await
    }
}

fn dict(pairs: &[(&str, Value)]) -> Dictionary {
    let mut d = Dictionary::new();
    for (k, v) in pairs {
        d.insert((*k).into(), v.clone());
    }
    d
}

// --- lockdown --------------------------------------------------------------

/// Some(true/false) for Developer Mode, None when the device does not say.
pub async fn developer_mode(session: &Session) -> Result<Option<bool>, String> {
    let mut s = ServiceConn::open(session, LOCKDOWN).await?;
    let reply = s.request(&dict(&[
        ("Label", Value::String("BariStore".into())),
        ("Request", Value::String("GetValue".into())),
        ("Domain", Value::String("com.apple.security.mac.amfi".into())),
        ("Key", Value::String("DeveloperModeStatus".into())),
    ])).await?;
    Ok(reply.get("Value").and_then(Value::as_boolean))
}

// --- AFC -------------------------------------------------------------------
//
// Apple File Connection over a house_arrest/lockdown service. Wire format
// (read from pymobiledevice3 `services/afc.py`, MIT; jkcoxson/idevice, MIT;
// original code, nothing copied): "CFA6LPAA" magic + four u64 LE
// (entire_length, this_length, packet_num, operation); header payload then
// data; replies OP_STATUS(0x01, u64 LE AFC error)/OP_DATA(0x02)/
// OP_OPEN_RESULT(0x0E). Writes 1 MiB per request; reads 256 KiB. No socket
// timeouts
// (rootshell); wait on a channel; `connect` has no time limit.

const AFC_MAGIC: &[u8; 8] = b"CFA6LPAA";
const OP_STATUS: u64 = 0x01;
const OP_DATA: u64 = 0x02;
const OP_READ_DIR: u64 = 0x03;
const OP_REMOVE: u64 = 0x08;
const OP_MKDIR: u64 = 0x09;
const OP_GET_FILE_INFO: u64 = 0x0A;
const OP_OPEN: u64 = 0x0D;
const OP_OPEN_RESULT: u64 = 0x0E;
const OP_READ: u64 = 0x0F;
const OP_WRITE: u64 = 0x10;
const OP_CLOSE: u64 = 0x14;
const OP_REMOVE_PATH_AND_CONTENTS: u64 = 0x22;
pub const READ: u64 = 1;
pub const WRITE_TRUNCATE: u64 = 3;
/// AFC `OBJECT_NOT_FOUND`: tolerated (a path already gone, etc.).
pub const AFC_OBJECT_NOT_FOUND: u64 = 8;

/// One AFC request failure: a non-zero device status, or a transport/decode
/// problem. `operation` + `code` carried so callers can tolerate e.g.
/// `OBJECT_NOT_FOUND`.
#[derive(Debug)]
pub enum AfcFail {
    /// device answered AFC status != 0 (operation, AFC error code)
    Status(u64, u64),
    /// transport / decode / local problem
    Other(String),
}

impl AfcFail {
    pub fn is_object_not_found(&self) -> bool {
        matches!(self, AfcFail::Status(_, AFC_OBJECT_NOT_FOUND))
    }
}

impl std::fmt::Display for AfcFail {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            AfcFail::Status(op, code) => write!(f, "AFC error {code} (operation 0x{op:X})"),
            AfcFail::Other(m) => write!(f, "{m}"),
        }
    }
}

impl std::error::Error for AfcFail {}

impl From<std::io::Error> for AfcFail {
    fn from(e: std::io::Error) -> AfcFail {
        AfcFail::Other(e.to_string())
    }
}

impl From<AfcFail> for String {
    fn from(e: AfcFail) -> String {
        e.to_string()
    }
}

/// Builds one AFC request packet. `packet_num` echoed back in replies.
fn build_packet(packet_num: u64, op: u64, header_payload: &[u8], data: &[u8]) -> Vec<u8> {
    let this = 40 + header_payload.len() as u64;
    let total = this + data.len() as u64;
    let mut out = AFC_MAGIC.to_vec();
    for v in [total, this, packet_num, op] {
        out.extend_from_slice(&v.to_le_bytes());
    }
    out.extend_from_slice(header_payload);
    out.extend_from_slice(data);
    out
}

/// A null-terminated string list (READ_DIR names, GET_FILE_INFO key/values):
/// lossy UTF-8; the piece after a final NUL and an unterminated tail are
/// dropped; interior empty pieces kept. `.`/`..` kept; caller filters.
fn parse_cstring_list(body: &[u8]) -> Vec<String> {
    let mut parts: Vec<String> = body.split(|b| *b == 0).map(|s| String::from_utf8_lossy(s).into_owned()).collect();
    if body.is_empty() {
        return Vec::new();
    }
    if body.last() == Some(&0) {
        parts.pop(); // empty piece after the final NUL
    } else {
        parts.pop(); // unterminated tail can't be trusted
    }
    parts
}

/// Alternating key/value null-terminated list -> pairs; odd tail ignored.
fn parse_key_value_list(body: &[u8]) -> std::collections::BTreeMap<String, String> {
    let parts = parse_cstring_list(body);
    let mut map = std::collections::BTreeMap::new();
    let mut it = parts.into_iter();
    while let (Some(k), Some(v)) = (it.next(), it.next()) {
        map.insert(k, v);
    }
    map
}

/// AFC `st_ifmt` values (pymobiledevice3): S_IFDIR/S_IFREG/S_IFLNK/S_IFCHR/
/// S_IFBLK/S_IFIFO/S_IFSOCK. Anything not a plain dir/file/link is `Other`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FileKind {
    Dir,
    File,
    Symlink,
    Other,
}

impl FileKind {
    pub fn from_afc(s: &str) -> FileKind {
        match s {
            "S_IFDIR" => FileKind::Dir,
            "S_IFREG" => FileKind::File,
            "S_IFLNK" => FileKind::Symlink,
            _ => FileKind::Other,
        }
    }
}

/// One entry's metadata from GET_FILE_INFO. `st_mtime` is nanoseconds since
/// the epoch on iOS; `st_size` a u64; a symlink carries `LinkTarget`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct FileInfo {
    pub name: String,
    pub kind: FileKind,
    pub size: u64,
    pub mtime_ns: u64,
    pub link_target: Option<String>,
}

impl FileInfo {
    pub fn is_dir(&self) -> bool {
        self.kind == FileKind::Dir
    }
    pub fn is_symlink(&self) -> bool {
        self.kind == FileKind::Symlink
    }
}

/// Parses a GET_FILE_INFO body; `name` is the basename the caller asked for.
fn parse_file_info(body: &[u8], name: &str) -> Result<FileInfo, AfcFail> {
    let kv = parse_key_value_list(body);
    let kind = FileKind::from_afc(kv.get("st_ifmt").map(String::as_str).unwrap_or(""));
    let size = kv.get("st_size").and_then(|s| s.parse::<u64>().ok()).unwrap_or(0);
    let mtime_ns = kv.get("st_mtime").and_then(|s| s.parse::<u64>().ok()).unwrap_or(0);
    // pymobiledevice3: `LinkTarget`; tolerate lower-case variants
    let link_target = kv.get("LinkTarget").or_else(|| kv.get("st_linktarget"))
        .or_else(|| kv.get("Link_Target")).filter(|s| !s.is_empty()).cloned();
    Ok(FileInfo { name: name.to_string(), kind, size, mtime_ns, link_target })
}

/// A device-supplied entry name is safe to use as a single path component:
/// not empty, not `.`/`..`, no separators, no NUL, not absolute.
fn safe_name(name: &str) -> bool {
    !name.is_empty() && name != "." && name != ".."
        && !name.contains('/') && !name.contains('\\') && !name.contains('\0')
}

/// Joins `name` (already `safe_name`) under remote `base`, POSIX-style.
fn join_remote(base: &str, name: &str) -> String {
    let base = base.trim_end_matches('/');
    if base.is_empty() {
        format!("/{name}")
    } else {
        format!("{base}/{name}")
    }
}

/// Entries a recursive copy reports it did not transfer.
#[derive(Clone, Debug)]
pub struct Skipped {
    /// path relative to the copy root, `/`-separated
    pub path: String,
    pub reason: String,
}

/// What a recursive pull/push copied.
#[derive(Clone, Debug, Default)]
pub struct TreeStats {
    pub files: u64,
    pub dirs: u64,
    pub bytes: u64,
    pub skipped: Vec<Skipped>,
}

pub struct Afc {
    s: ServiceConn,
    packet: u64,
}

impl Afc {
    pub async fn open(session: &Session) -> Result<Afc, String> {
        Ok(Afc { s: ServiceConn::open(session, AFC).await?, packet: 0 })
    }

    pub fn from_service(s: ServiceConn) -> Afc {
        Afc { s, packet: 0 }
    }

    async fn op(&mut self, op: u64, header_payload: &[u8], data: &[u8]) -> Result<Vec<u8>, AfcFail> {
        let out = build_packet(self.packet, op, header_payload, data);
        self.packet += 1;
        self.s.conn.write_all(&out).await?;
        let head = self.s.conn.read_exact(40).await?;
        if &head[..8] != AFC_MAGIC {
            return Err(AfcFail::Other("bad AFC reply".into()));
        }
        let entire = u64::from_le_bytes(head[8..16].try_into().unwrap());
        let rop = u64::from_le_bytes(head[32..40].try_into().unwrap());
        if !(40..=(64 << 20)).contains(&entire) {
            return Err(AfcFail::Other(format!("bad AFC length {entire}")));
        }
        let body = if entire > 40 { self.s.conn.read_exact((entire - 40) as usize).await? } else { Vec::new() };
        match rop {
            OP_STATUS => {
                let code = body.get(..8).map(|b| u64::from_le_bytes(b.try_into().unwrap())).unwrap_or(0);
                if code != 0 {
                    return Err(AfcFail::Status(op, code));
                }
                Ok(Vec::new())
            }
            OP_DATA | OP_OPEN_RESULT => Ok(body),
            other => Err(AfcFail::Other(format!("unexpected AFC reply 0x{other:X}"))),
        }
    }

    fn path(p: &str) -> Vec<u8> {
        let mut v = p.as_bytes().to_vec();
        v.push(0);
        v
    }

    pub async fn mkdir(&mut self, path: &str) -> Result<(), String> {
        self.op(OP_MKDIR, &Self::path(path), &[]).await.map(|_| ()).map_err(Into::into)
    }

    pub async fn remove(&mut self, path: &str) -> Result<(), String> {
        self.op(OP_REMOVE, &Self::path(path), &[]).await.map(|_| ()).map_err(Into::into)
    }

    /// READ_DIR(0x03): entry names (device order, `.`/`..` dropped, unsafe
    /// names dropped); OBJECT_NOT_FOUND -> empty list.
    pub async fn read_dir(&mut self, path: &str) -> Result<Vec<String>, String> {
        match self.op(OP_READ_DIR, &Self::path(path), &[]).await {
            Ok(body) => Ok(parse_cstring_list(&body).into_iter()
                .filter(|n| n != "." && n != ".." && safe_name(n)).collect()),
            Err(e) if e.is_object_not_found() => Ok(Vec::new()),
            Err(e) => Err(e.to_string()),
        }
    }

    /// GET_FILE_INFO(0x0A): `None` when the path is missing (OBJECT_NOT_FOUND).
    /// A symlink is reported as `FileKind::Symlink`; it is never followed.
    pub async fn file_info(&mut self, path: &str) -> Result<Option<FileInfo>, String> {
        let name = path.rsplit('/').next().unwrap_or(path).to_string();
        match self.op(OP_GET_FILE_INFO, &Self::path(path), &[]).await {
            Ok(body) => Ok(Some(parse_file_info(&body, &name)?)),
            Err(e) if e.is_object_not_found() => Ok(None),
            Err(e) => Err(e.to_string()),
        }
    }

    /// `mkdir -p`: create `path` and missing parents; existing components ok.
    pub async fn mkdir_p(&mut self, path: &str) -> Result<(), String> {
        let mut current = String::new();
        for part in path.split('/').filter(|p| !p.is_empty()) {
            current.push('/');
            current.push_str(part);
            // a component that already exists is not an error
            let _ = self.mkdir(&current).await;
        }
        // final directory must now exist
        match self.file_info(path).await? {
            Some(info) if info.is_dir() => Ok(()),
            _ => Err(format!("cannot create directory {path}")),
        }
    }

    /// REMOVE_PATH_AND_CONTENTS(0x22) `rm -rf`; OBJECT_NOT_FOUND tolerated.
    pub async fn remove_path_and_contents(&mut self, path: &str) -> Result<(), String> {
        match self.op(OP_REMOVE_PATH_AND_CONTENTS, &Self::path(path), &[]).await {
            Ok(_) => Ok(()),
            Err(e) if e.is_object_not_found() => Ok(()),
            Err(e) => Err(e.to_string()),
        }
    }

    async fn fopen(&mut self, path: &str, mode: u64) -> Result<u64, String> {
        let mut payload = mode.to_le_bytes().to_vec();
        payload.extend_from_slice(&Self::path(path));
        let body = self.op(OP_OPEN, &payload, &[]).await?;
        body.get(..8).map(|b| u64::from_le_bytes(b.try_into().unwrap())).ok_or_else(|| "AFC open without handle".into())
    }

    async fn fclose(&mut self, handle: u64) -> Result<(), String> {
        self.op(OP_CLOSE, &handle.to_le_bytes(), &[]).await.map(|_| ()).map_err(Into::into)
    }

    /// Writes `total` bytes from `data` (bytes in memory, or a file read a
    /// piece at a time) to `path`.
    pub async fn write_file(&mut self, path: &str, data: &mut dyn std::io::Read, total: u64,
                            progress: &mut dyn FnMut(u64, u64)) -> Result<(), String> {
        let handle = self.fopen(path, WRITE_TRUNCATE).await?;
        let mut sent = 0;
        // 1 MiB per write, as libimobiledevice's afcclient and idevice use:
        // a whole one (a read of rootshell's brings 32 KB, and each write is
        // a round trip to the device: 1.2.0 sent 32 KB writes).
        let mut chunk = vec![0u8; 1 << 20];
        loop {
            let n = match crate::rootshell::files::read_full(data, &mut chunk) {
                Ok(0) => break,
                Ok(n) => n,
                Err(e) => {
                    let _ = self.fclose(handle).await;
                    return Err(e.to_string());
                }
            };
            if let Err(e) = self.op(OP_WRITE, &handle.to_le_bytes(), &chunk[..n]).await {
                let _ = self.fclose(handle).await;
                return Err(e.to_string());
            }
            sent += n as u64;
            progress(sent, total);
        }
        self.fclose(handle).await
    }

    pub async fn read_file(&mut self, path: &str, limit: usize) -> Result<Vec<u8>, String> {
        let handle = self.fopen(path, READ).await?;
        let mut out = Vec::new();
        while out.len() < limit {
            let mut req = handle.to_le_bytes().to_vec();
            req.extend_from_slice(&(256u64 * 1024).to_le_bytes());
            let block = self.op(OP_READ, &req, &[]).await?;
            if block.is_empty() {
                break;
            }
            out.extend_from_slice(&block);
        }
        let _ = self.fclose(handle).await;
        Ok(out)
    }

    /// Streams a remote regular file to a local file in 256 KiB pieces; never
    /// reads it all into memory. `progress` gets bytes-so-far. A read error
    /// closes the remote handle; local write error propagates. Bytes copied.
    pub async fn read_to_file(&mut self, path: &str, out: &mut std::fs::File,
                             progress: &mut (dyn FnMut(u64) + Send)) -> Result<u64, String> {
        use std::io::Write;
        let handle = self.fopen(path, READ).await?;
        let mut done: u64 = 0;
        let result = loop {
            let mut req = handle.to_le_bytes().to_vec();
            req.extend_from_slice(&(256u64 * 1024).to_le_bytes());
            match self.op(OP_READ, &req, &[]).await {
                Ok(block) if block.is_empty() => break Ok(done),
                Ok(block) => {
                    if let Err(e) = crate::rt::block_in_place(|| out.write_all(&block)) {
                        break Err(e.to_string());
                    }
                    done += block.len() as u64;
                    progress(done);
                }
                Err(e) => break Err(e.to_string()),
            }
        };
        let _ = self.fclose(handle).await;
        result
    }

    /// Recursively pull `remote` into `local`, streaming. No symlinks/unsafe
    /// names; filtered entries skipped; per-entry errors recorded; `filter`
    /// never weakens safe-name/symlink policy; `OBJECT_NOT_FOUND` tolerated.
    pub async fn pull_tree(&mut self, remote: &str, local: &std::path::Path,
                           filter: &(dyn Fn(&str) -> bool + Sync),
                           progress: &mut (dyn FnMut(u64) + Send)) -> Result<TreeStats, String> {
        let mut stats = TreeStats::default();
        let mut total: u64 = 0;
        // iterative (no async recursion); stack of (remote, local, rel)
        let mut stack: Vec<(String, std::path::PathBuf, String)> =
            vec![(remote.trim_end_matches('/').to_string(), local.to_path_buf(), String::new())];
        crate::rt::block_in_place(|| crate::rootshell::files::make_dirs(local)).map_err(|e| e.to_string())?;
        stats.dirs += 1;
        while let Some((r, l, rel)) = stack.pop() {
            for name in self.read_dir(&r).await? {
                let rpath = join_remote(&r, &name);
                let rel_child = if rel.is_empty() { name.clone() } else { format!("{rel}/{name}") };
                if !filter(&rel_child) {
                    stats.skipped.push(Skipped { path: rel_child, reason: "filtered".into() });
                    continue;
                }
                let info = match self.file_info(&rpath).await {
                    Ok(Some(info)) => info,
                    Ok(None) => { stats.skipped.push(Skipped { path: rel_child, reason: "OBJECT_NOT_FOUND".into() }); continue; }
                    Err(e) => { stats.skipped.push(Skipped { path: rel_child, reason: e }); continue; }
                };
                if info.is_symlink() {
                    // policy: never follow a symlink; never write out of root
                    stats.skipped.push(Skipped { path: rel_child, reason: "symlink".into() });
                    continue;
                }
                if info.is_dir() {
                    let lchild = l.join(&name);
                    if let Err(e) = crate::rt::block_in_place(|| crate::rootshell::files::make_dirs(&lchild)) {
                        stats.skipped.push(Skipped { path: rel_child, reason: e.to_string() });
                        continue;
                    }
                    stats.dirs += 1;
                    stack.push((rpath, lchild, rel_child));
                } else if info.kind == FileKind::File {
                    let lchild = l.join(&name);
                    let before = total;
                    // retry locked/busy; skipNonCopyable + retry policy
                    let mut attempt = 0u32;
                    let copy_res = loop {
                        match self.copy_one(&rpath, &lchild, &mut |n| { total = before + n; progress(total); }).await {
                            Ok(n) => break Ok(n),
                            Err(e) if crate::backup::should_retry_locked(&e, attempt) => {
                                attempt += 1;
                                crate::rt::time::sleep(std::time::Duration::from_millis(200)).await;
                                continue;
                            }
                            Err(e) => break Err(e),
                        }
                    };
                    match copy_res {
                        Ok(n) => { stats.files += 1; stats.bytes += n; }
                        Err(e) => { stats.skipped.push(Skipped { path: rel_child, reason: e }); continue; }
                    }
                } else {
                    stats.skipped.push(Skipped { path: rel_child, reason: "not a regular file".into() });
                }
            }
        }
        Ok(stats)
    }

    async fn copy_one(&mut self, rpath: &str, lchild: &std::path::Path, progress: &mut (dyn FnMut(u64) + Send))
        -> Result<u64, String>
    {
        let mut file = crate::rt::block_in_place(|| std::fs::File::create(lchild)).map_err(|e| e.to_string())?;
        let n = self.read_to_file(rpath, &mut file, progress).await?;
        Ok(n)
    }


}


// --- installation_proxy ----------------------------------------------------

/// Uploads the IPA at `ipa` (read from the file a piece at a time) to
/// /PublicStaging and installs it as a developer package.
pub async fn install(session: &Session, ipa: &std::path::Path, progress: &mut dyn FnMut(&str, u32))
    -> Result<(), String>
{
    let remote = format!("/PublicStaging/baristore-{}.ipa", &uuid::Uuid::new_v4().simple().to_string()[..12]);
    {
        let started = std::time::Instant::now();
        let mut file = std::fs::File::open(ipa).map_err(|e| e.to_string())?;
        let size = file.metadata().map_err(|e| e.to_string())?.len();
        let mut afc = Afc::open(session).await?;
        let _ = afc.mkdir("/PublicStaging").await;
        afc.write_file(&remote, &mut file, size, &mut |done, total| {
            progress("Uploading", (done * 100 / total.max(1)) as u32);
        }).await?;
        let secs = started.elapsed().as_secs_f64();
        crate::logf!("install: sent {} MB in {secs:.1} s ({:.1} MB/s)", size / 1_000_000,
                     size as f64 / 1e6 / secs.max(0.001));
    }
    let result = async {
        let mut s = ServiceConn::open(session, INSTALL).await?;
        s.send(&dict(&[
            ("Command", Value::String("Install".into())),
            ("ClientOptions", Value::Dictionary(dict(&[("PackageType", Value::String("Developer".into()))]))),
            ("PackagePath", Value::String(remote.clone())),
        ])).await?;
        loop {
            let reply = s.recv().await?;
            if let Some(e) = reply.get("Error") {
                let detail = reply.get("ErrorDescription").and_then(Value::as_string).unwrap_or("");
                return Err(format!("install failed: {} {detail}", e.as_string().unwrap_or("error")));
            }
            let status = reply.get("Status").and_then(Value::as_string).unwrap_or("");
            if status == "Complete" {
                return Ok(());
            }
            let pct = reply.get("PercentComplete").and_then(Value::as_unsigned_integer).unwrap_or(0);
            progress(status, pct as u32);
        }
    }.await;
    if let Ok(mut afc) = Afc::open(session).await {
        let _ = afc.remove(&remote).await;
    }
    result
}

pub async fn uninstall(session: &Session, bundle_id: &str) -> Result<(), String> {
    let mut s = ServiceConn::open(session, INSTALL).await?;
    s.send(&dict(&[
        ("Command", Value::String("Uninstall".into())),
        ("ApplicationIdentifier", Value::String(bundle_id.into())),
    ])).await?;
    loop {
        let reply = s.recv().await?;
        if let Some(e) = reply.get("Error") {
            return Err(format!("uninstall failed: {e:?}"));
        }
        if reply.get("Status").and_then(Value::as_string) == Some("Complete") {
            return Ok(());
        }
    }
}

/// Installs a provisioning profile (misagent, as idevice's MIT client and
/// AltServer/SideStore's refresh use it): an installed app signed with a
/// certificate the profile lists runs until the new profile expires.
pub async fn install_profile(session: &Session, profile: &[u8]) -> Result<(), String> {
    let mut s = ServiceConn::open(session, MISAGENT).await?;
    let reply = s.request(&dict(&[
        ("MessageType", Value::String("Install".into())),
        ("Profile", Value::Data(profile.to_vec())),
        ("ProfileType", Value::String("Provisioning".into())),
    ])).await?;
    match reply.get("Status").and_then(Value::as_unsigned_integer) {
        Some(0) => Ok(()),
        status => Err(format!("the device refused the profile (status {status:?})")),
    }
}

/// User apps: bundle id, names, version, signer.
pub async fn installed_apps(session: &Session) -> Result<Vec<Dictionary>, String> {
    let mut s = ServiceConn::open(session, INSTALL).await?;
    let attrs: Vec<Value> = ["CFBundleIdentifier", "CFBundleDisplayName", "CFBundleName",
        "CFBundleShortVersionString", "CFBundleVersion", "CFBundleExecutable", "SignerIdentity", "ProfileValidated", "Path"]
        .iter().map(|s| Value::String((*s).into())).collect();
    s.send(&dict(&[
        ("Command", Value::String("Browse".into())),
        ("ClientOptions", Value::Dictionary(dict(&[
            ("ApplicationType", Value::String("User".into())),
            ("ReturnAttributes", Value::Array(attrs)),
        ]))),
    ])).await?;
    let mut apps = Vec::new();
    loop {
        let reply = s.recv().await?;
        if let Some(Value::Array(list)) = reply.get("CurrentList") {
            apps.extend(list.iter().filter_map(|v| v.as_dictionary().cloned()));
        }
        if let Some(e) = reply.get("Error") {
            return Err(format!("listing apps failed: {e:?}"));
        }
        if reply.get("Status").and_then(Value::as_string) == Some("Complete") {
            return Ok(apps);
        }
    }
}

// --- house_arrest ----------------------------------------------------------

/// AFC rooted in an app's container (VendContainer) or Documents (VendDocuments).
pub async fn app_container(session: &Session, bundle_id: &str, documents_only: bool) -> Result<Afc, String> {
    let mut s = ServiceConn::open(session, HOUSE_ARREST).await?;
    let reply = s.request(&dict(&[
        ("Command", Value::String(if documents_only { "VendDocuments" } else { "VendContainer" }.into())),
        ("Identifier", Value::String(bundle_id.into())),
    ])).await?;
    if let Some(e) = reply.get("Error") {
        return Err(format!("cannot open the container of {bundle_id}: {e:?}"));
    }
    Ok(Afc::from_service(s))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn afc_opcodes_match_pymobiledevice3() {
        assert_eq!(OP_READ_DIR, 0x03);
        assert_eq!(OP_GET_FILE_INFO, 0x0A);
        assert_eq!(OP_REMOVE_PATH_AND_CONTENTS, 0x22);
        assert_eq!(READ, 1);
        assert_eq!(WRITE_TRUNCATE, 3);
        assert_eq!(AFC_OBJECT_NOT_FOUND, 8);
    }

    #[test]
    fn build_packet_layout() {
        // magic, total, this, packet, op, payload; u64 LE; total=this+data
        let pkt = build_packet(7, OP_READ_DIR, b"/Documents\0", b"");
        assert_eq!(&pkt[..8], b"CFA6LPAA");
        let total = u64::from_le_bytes(pkt[8..16].try_into().unwrap());
        let this = u64::from_le_bytes(pkt[16..24].try_into().unwrap());
        let num = u64::from_le_bytes(pkt[24..32].try_into().unwrap());
        let op = u64::from_le_bytes(pkt[32..40].try_into().unwrap());
        assert_eq!(num, 7);
        assert_eq!(op, OP_READ_DIR);
        assert_eq!(this, 40 + 11);
        assert_eq!(total, this); // no data
        assert_eq!(&pkt[40..], b"/Documents\0");

        let pkt = build_packet(1, OP_OPEN, &[0u8; 8], b"abc");
        let total = u64::from_le_bytes(pkt[8..16].try_into().unwrap());
        let this = u64::from_le_bytes(pkt[16..24].try_into().unwrap());
        assert_eq!(total, this + 3);
    }

    #[test]
    fn cstring_list_parsing() {
        assert_eq!(parse_cstring_list(b".\0..\0Documents\0Library\0file.txt\0"),
                   vec![".", "..", "Documents", "Library", "file.txt"]);
        // unterminated tail dropped
        assert_eq!(parse_cstring_list(b"a\0b"), vec!["a"]);
        assert_eq!(parse_cstring_list(b""), Vec::<String>::new());
        // lossy UTF-8, never panic
        assert!(!parse_cstring_list(&[b'x', 0xff, 0, 0]).is_empty());
    }

    #[test]
    fn key_value_list_parsing() {
        let kv = parse_key_value_list(b"st_ifmt\x00S_IFREG\x00st_size\x001234\x00st_mtime\x005\x00");
        assert_eq!(kv.get("st_ifmt").map(String::as_str), Some("S_IFREG"));
        assert_eq!(kv.get("st_size").map(String::as_str), Some("1234"));
        assert_eq!(kv.get("st_mtime").map(String::as_str), Some("5"));
        // odd tail ignored
        let kv = parse_key_value_list(b"a\0b\0c");
        assert_eq!(kv.get("a").map(String::as_str), Some("b"));
        assert!(!kv.contains_key("c"));
    }

    #[test]
    fn file_info_parsing() {
        // GET_FILE_INFO body -> FileInfo
        let body = b"st_ifmt\0S_IFREG\0st_size\0100\0st_mtime\01000000000\0";
        let info = parse_file_info(body, "x.txt").unwrap();
        assert_eq!(info.kind, FileKind::File);
        assert_eq!(info.size, 100);
        assert_eq!(info.mtime_ns, 1_000_000_000); // nanoseconds
        assert_eq!(info.name, "x.txt");
        assert!(!info.is_dir() && !info.is_symlink());

        let body = b"st_ifmt\0S_IFDIR\0st_size\045\0";
        assert_eq!(parse_file_info(body, "d").unwrap().kind, FileKind::Dir);

        let body = b"st_ifmt\0S_IFLNK\0LinkTarget\0/Documents/evil\0";
        let info = parse_file_info(body, "l").unwrap();
        assert!(info.is_symlink());
        assert_eq!(info.link_target.as_deref(), Some("/Documents/evil"));

        assert_eq!(FileKind::from_afc("S_IFSOCK"), FileKind::Other);
        assert_eq!(FileKind::from_afc("S_IFCHR"), FileKind::Other);
    }

    #[test]
    fn safe_name_rejects_escape() {
        assert!(safe_name("file.txt"));
        assert!(safe_name("Documents"));
        assert!(safe_name(".hidden")); // hidden ok at AFC layer; filtered later
        assert!(!safe_name(""));
        assert!(!safe_name("."));
        assert!(!safe_name(".."));
        assert!(!safe_name("a/b"));
        assert!(!safe_name("a\\b")); // backslash separator on some FS
        assert!(!safe_name("a\0b"));
        assert!(!safe_name("/abs"));
    }

    #[test]
    fn remote_join_is_safe() {
        assert_eq!(join_remote("/Documents", "x.txt"), "/Documents/x.txt");
        assert_eq!(join_remote("/Documents/", "x.txt"), "/Documents/x.txt");
        assert_eq!(join_remote("/", "x.txt"), "/x.txt");
        assert_eq!(join_remote("/Documents", "Sub"), "/Documents/Sub");
    }

    #[test]
    fn afc_error_display_and_not_found() {
        let e = AfcFail::Status(OP_READ_DIR, AFC_OBJECT_NOT_FOUND);
        assert!(e.is_object_not_found());
        assert!(e.to_string().contains("AFC error 8"), "{e}");
        assert!(!AfcFail::Other("io".into()).is_object_not_found());
    }
}
