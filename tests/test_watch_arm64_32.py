import datetime
import struct
import unittest

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from baristore import crypto
from baristore.sign import codesign


def _make_identity():
    key = rsa.generate_private_key(65537, 2048, backend=crypto.BACKEND)
    name = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "Test")])
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(minutes=5)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=30))
        .sign(key, hashes.SHA256(), crypto.BACKEND)
    )
    return codesign.Identity(cert.public_bytes(serialization.Encoding.DER), [], key, "TEAM123456", "Test")


def _make_arm64_32_slice(total_size=0x8000):
    """Minimal little-endian arm64_32 Mach-O with __TEXT and __LINKEDIT LC_SEGMENTs."""
    # section header is 68 bytes, segment_command is 56 bytes
    sec_off = 28 + 56 + 68 + 56 + 16  # leave room for LC_CODE_SIGNATURE (16 bytes)
    sec_off = (sec_off + 255) & ~255
    text_seg = struct.pack(
        "<II16sIIIIIIII",
        codesign.LC_SEGMENT,
        56 + 68,
        b"__TEXT\0",
        0x4000,
        total_size - 0x4000,
        0,
        0x4000,
        5,
        5,
        1,
        0,
    )
    text_sec = struct.pack(
        "<16s16sIIIIIIIII",
        b"__text\0",
        b"__TEXT\0",
        0x4000 + sec_off,
        16,
        sec_off,
        2,
        0,
        0,
        0,
        0,
        0,
    )
    linkedit_seg = struct.pack(
        "<II16sIIIIIIII",
        codesign.LC_SEGMENT,
        56,
        b"__LINKEDIT\0",
        0x8000,
        0x4000,
        0x4000,
        total_size - 0x4000,
        1,
        1,
        0,
        0,
    )
    cmds = text_seg + text_sec + linkedit_seg
    header = struct.pack(
        "<IIIIIII",
        0xFEEDFACE,
        codesign.CPU_TYPE_ARM64_32,
        1,
        codesign.MH_EXECUTE,
        2,
        len(cmds),
        0,
    )
    buf = bytearray(total_size)
    buf[:len(header) + len(cmds)] = header + cmds
    return bytes(buf)


def _make_arm64_slice(total_size=0x8000):
    """Minimal little-endian arm64 Mach-O with __TEXT and __LINKEDIT LC_SEGMENT_64s."""
    sec_off = 32 + 72 + 80 + 72 + 16
    sec_off = (sec_off + 255) & ~255
    text_seg = struct.pack(
        "<II16sQQQQIIII",
        codesign.LC_SEGMENT_64,
        72 + 80,
        b"__TEXT\0",
        0x100000000,
        total_size - 0x4000,
        0,
        0x4000,
        5,
        5,
        1,
        0,
    )
    text_sec = struct.pack(
        "<16s16sQQIIIIIIII",
        b"__text\0",
        b"__TEXT\0",
        0x100000000 + sec_off,
        16,
        sec_off,
        2,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    linkedit_seg = struct.pack(
        "<II16sQQQQIIII",
        codesign.LC_SEGMENT_64,
        72,
        b"__LINKEDIT\0",
        0x100004000,
        0x4000,
        0x4000,
        total_size - 0x4000,
        1,
        1,
        0,
        0,
    )
    cmds = text_seg + text_sec + linkedit_seg
    header = struct.pack(
        "<IIIIIIII",
        0xFEEDFACF,
        0x0100000C,
        0,
        codesign.MH_EXECUTE,
        2,
        len(cmds),
        0,
        0,
    )
    buf = bytearray(total_size)
    buf[:len(header) + len(cmds)] = header + cmds
    return bytes(buf)


def _make_fat(slices):
    pos = 8 + 20 * len(slices)
    placed = []
    for _, _, d in slices:
        pos = (pos + 16383) & ~16383
        placed.append(pos)
        pos += len(d)
    out = bytearray(struct.pack(">II", 0xCAFEBABE, len(slices)))
    for (cpu, sub, d), at in zip(slices, placed):
        out += struct.pack(">5I", cpu, sub, at, len(d), 14)
    for (_, _, d), at in zip(slices, placed):
        out += b"\0" * (at - len(out))
        out += d
    return bytes(out)


class Arm64_32SigningTests(unittest.TestCase):
    def test_is_arm64_32_detection(self):
        arm64_32 = _make_arm64_32_slice()
        arm64 = _make_arm64_slice()
        self.assertTrue(codesign.is_arm64_32(arm64_32))
        self.assertFalse(codesign.is_arm64_32(arm64))
        self.assertTrue(codesign.is_32bit(arm64_32))

    def test_fat_watch_binary_preserves_and_signs_arm64_32_and_arm64(self):
        ident = _make_identity()
        fat = _make_fat([
            (codesign.CPU_TYPE_ARM64_32, 1, _make_arm64_32_slice()),
            (0x0100000C, 0, _make_arm64_slice()),
        ])
        target = codesign.Target(
            "com.example.app.TEAM123456.watchkitapp",
            {"application-identifier": "TEAM123456.com.example.app.TEAM123456.watchkitapp"},
            b"<plist/>",
            b"<plist/>",
            set(),
        )
        signed = codesign.sign_macho(fat, target, ident)
        self.assertEqual(struct.unpack_from(">I", signed, 0)[0], 0xCAFEBABE)
        count = struct.unpack_from(">I", signed, 4)[0]
        self.assertEqual(count, 2)

        s0 = codesign.fat_slices(signed)[0]
        s1 = codesign.fat_slices(signed)[1]
        self.assertEqual(s0[0], codesign.CPU_TYPE_ARM64_32)
        self.assertEqual(s1[0], 0x0100000C)

        d0 = signed[s0[2]:s0[2] + s0[3]]
        d1 = signed[s1[2]:s1[2] + s1[3]]
        m0 = codesign.Thin(d0, len(d0))
        m1 = codesign.Thin(d1, len(d1))
        self.assertTrue(m0.is_arm64_32)
        self.assertFalse(m1.is_arm64_32)
        self.assertIsNotNone(m0.signature)
        self.assertIsNotNone(m1.signature)
        self.assertEqual(m0.signature[1] + m0.signature[2], len(d0))
        self.assertEqual(m1.signature[1] + m1.signature[2], len(d1))


if __name__ == "__main__":
    unittest.main()
