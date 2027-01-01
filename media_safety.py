#!/usr/bin/env python3
"""Zero-dependency binary media validation, EXIF/XMP GPS leak detection, and metadata stripping.

Shared by check_integrity.py and research.py (archive-media) to ensure:
1. HTML/Cloudflare/error pages never silently land in documents/ or photos/ as .jpg/.png/.pdf.
2. Embedded EXIF/XMP GPS coordinates in JPEG, PNG, WebP, or TIFF images are detected and stripped.
"""
from __future__ import annotations

import pathlib
import re
import struct
import zlib

_EXT_TO_FORMAT = {
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".png": "png",
    ".webp": "webp",
    ".gif": "gif",
    ".pdf": "pdf",
    ".tif": "tiff",
    ".tiff": "tiff",
    ".jp2": "jp2",
}

_XMP_GPS_RE = re.compile(
    rb"(?:exif:GPS(?:Latitude|Longitude|Position|Altitude|ImgDirection)|GPSLatitude|GPSLongitude|GPSPosition)\s*(?:=|>|:)",
    re.I,
)

_PNG_SAFE_CHUNKS = frozenset({
    b"IHDR", b"PLTE", b"IDAT", b"IEND",
    b"tRNS", b"cHRM", b"gAMA", b"iCCP", b"sBIT", b"sRGB", b"bKGD", b"pHYs",
})


def detect_media_format(raw: bytes) -> str:
    """Identify binary media format (or HTML/text error payload) from leading magic bytes."""
    if not raw:
        return "empty"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if raw.startswith(b"%PDF-"):
        return "pdf"
    if raw.startswith((b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")):
        return "tiff"
    if raw.startswith(b"\x00\x00\x00\x0cjP  \r\n\x87\n"):
        return "jp2"
    head = raw[:512].lstrip().lower()
    if head.startswith((b"<!doctype html", b"<html", b"<head", b"<title", b"<body", b"<script")):
        return "html"
    if head.startswith(b"<?xml") or b"<html" in head:
        return "html"
    if head.startswith(b"{") and b'"' in head:
        return "json"
    return "unknown"


def check_magic_bytes(raw_or_path: bytes | pathlib.Path | str, expected_ext: str = "") -> str | None:
    """Validate file magic bytes against expected extension. Returns an error message or None if valid."""
    if isinstance(raw_or_path, (str, pathlib.Path)):
        p = pathlib.Path(raw_or_path)
        ext = (expected_ext or p.suffix).lower()
        try:
            with p.open("rb") as fh:
                head = fh.read(512)
        except OSError as exc:
            return f"Cannot read media file {p}: {exc}"
    else:
        head = raw_or_path[:512]
        ext = expected_ext.lower()

    if ext and not ext.startswith("."):
        ext = "." + ext
    expected = _EXT_TO_FORMAT.get(ext)
    if expected is None:
        return None  # Unchecked extension

    actual = detect_media_format(head)
    if actual == "empty":
        return f"Empty file (0 bytes) for {ext}"
    if actual == "html":
        return f"HTML/error page saved as {ext} (likely block/redirect page, not a valid {expected.upper()})"
    if actual == "json":
        return f"JSON response saved as {ext} (not a valid {expected.upper()})"
    if actual != expected:
        return f"Magic-byte mismatch for {ext}: expected {expected.upper()}, got {actual.upper()}"
    return None


def _tiff_has_gps(data: bytes) -> bool:
    """Parse a classic TIFF header (little- or big-endian) and return True if GPS Lat/Lon or XMP GPS is present."""
    if len(data) < 8:
        return False
    endian_sig = data[:2]
    if endian_sig == b"II":
        endian = "<"
    elif endian_sig == b"MM":
        endian = ">"
    else:
        return False
    magic = struct.unpack_from(endian + "H", data, 2)[0]
    if magic != 42:
        return False
    ifd0_off = struct.unpack_from(endian + "I", data, 4)[0]
    if ifd0_off + 2 > len(data):
        return False

    gps_ifd_off: int | None = None
    count = struct.unpack_from(endian + "H", data, ifd0_off)[0]
    pos = ifd0_off + 2
    for _ in range(count):
        if pos + 12 > len(data):
            break
        tag, typ, cnt, val_off = struct.unpack_from(endian + "HHII", data, pos)
        if tag == 0x8825:  # GPSInfoIFDPointer
            gps_ifd_off = val_off
        elif tag == 0x02BC and cnt > 0:  # XMP packet embedded in TIFF
            if val_off + cnt <= len(data) and _XMP_GPS_RE.search(data[val_off : val_off + cnt]):
                return True
        pos += 12

    if gps_ifd_off is None or gps_ifd_off + 2 > len(data):
        return False
    g_count = struct.unpack_from(endian + "H", data, gps_ifd_off)[0]
    g_pos = gps_ifd_off + 2
    for _ in range(g_count):
        if g_pos + 12 > len(data):
            break
        g_tag = struct.unpack_from(endian + "H", data, g_pos)[0]
        # 0x0002 = GPSLatitude, 0x0004 = GPSLongitude
        if g_tag in (0x0002, 0x0004):
            return True
        g_pos += 12
    return False


def has_gps_metadata(raw_or_path: bytes | pathlib.Path | str, ext: str = "") -> str | None:
    """Return a diagnostic string if embedded EXIF or XMP GPS coordinates are present, else None."""
    if isinstance(raw_or_path, (str, pathlib.Path)):
        p = pathlib.Path(raw_or_path)
        ext = (ext or p.suffix).lower()
        try:
            raw = p.read_bytes()
        except OSError:
            return None
    else:
        raw = raw_or_path
        ext = ext.lower()

    fmt = detect_media_format(raw[:32])
    if fmt == "jpeg":
        pos = 2
        n = len(raw)
        while pos + 2 <= n:
            if raw[pos] != 0xFF:
                pos += 1
                continue
            while pos < n and raw[pos] == 0xFF:
                pos += 1
            if pos >= n:
                break
            marker = raw[pos]
            pos += 1
            if marker == 0xD9 or marker == 0xDA:  # EOI or SOS (scan data)
                break
            if marker == 0x00 or marker == 0x01 or (0xD0 <= marker <= 0xD8):
                continue
            if pos + 2 > n:
                break
            seg_len = struct.unpack_from(">H", raw, pos)[0]
            if seg_len < 2 or pos + seg_len > n:
                break
            payload = raw[pos + 2 : pos + seg_len]
            if marker == 0xE1:  # APP1
                if payload.startswith(b"Exif\x00\x00"):
                    if _tiff_has_gps(payload[6:]):
                        return "EXIF GPS coordinates in JPEG"
                elif payload.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
                    if _XMP_GPS_RE.search(payload):
                        return "XMP GPS coordinates in JPEG"
            pos += seg_len
        return None

    if fmt == "png":
        pos = 8
        n = len(raw)
        while pos + 12 <= n:
            clen = struct.unpack_from(">I", raw, pos)[0]
            ctype = raw[pos + 4 : pos + 8]
            cdata_end = pos + 8 + clen
            if cdata_end + 4 > n:
                break
            cdata = raw[pos + 8 : cdata_end]
            if ctype == b"eXIf":
                if _tiff_has_gps(cdata):
                    return "EXIF GPS coordinates in PNG"
            elif ctype in (b"iTXt", b"tEXt"):
                if _XMP_GPS_RE.search(cdata):
                    return "XMP GPS coordinates in PNG"
            elif ctype == b"zTXt":
                nul = cdata.find(b"\x00")
                if nul != -1 and nul + 2 <= len(cdata):
                    try:
                        decomp = zlib.decompress(cdata[nul + 2 :])
                        if _XMP_GPS_RE.search(decomp):
                            return "Compressed XMP GPS coordinates in PNG"
                    except zlib.error:
                        pass
            pos = cdata_end + 4
        return None

    if fmt == "webp":
        pos = 12
        n = len(raw)
        while pos + 8 <= n:
            cid = raw[pos : pos + 4]
            clen = struct.unpack_from("<I", raw, pos + 4)[0]
            cdata_end = pos + 8 + clen
            if cdata_end > n:
                break
            cdata = raw[pos + 8 : cdata_end]
            if cid == b"EXIF":
                tiff_data = cdata[6:] if cdata.startswith(b"Exif\x00\x00") else cdata
                if _tiff_has_gps(tiff_data):
                    return "EXIF GPS coordinates in WebP"
            elif cid == b"XMP ":
                if _XMP_GPS_RE.search(cdata):
                    return "XMP GPS coordinates in WebP"
            pos = cdata_end + (clen & 1)
        return None

    if fmt == "tiff":
        if _tiff_has_gps(raw):
            return "EXIF/XMP GPS coordinates in TIFF"
        return None

    return None


def strip_image_metadata(raw: bytes) -> bytes:
    """Strip EXIF, XMP, and comment metadata from JPEG, PNG, or WebP bytes without re-encoding pixels."""
    fmt = detect_media_format(raw[:32])
    if fmt == "jpeg":
        out = bytearray(b"\xff\xd8")
        pos = 2
        n = len(raw)
        while pos + 2 <= n:
            if raw[pos] != 0xFF:
                out.extend(raw[pos:])
                break
            ff_start = pos
            while pos < n and raw[pos] == 0xFF:
                pos += 1
            if pos >= n:
                break
            marker = raw[pos]
            pos += 1
            if marker == 0xD9:  # EOI
                out.extend(b"\xff\xd9")
                break
            if marker == 0xDA:  # SOS -> keep header + scan data through end
                out.extend(raw[ff_start:])
                break
            if marker == 0x00 or marker == 0x01 or (0xD0 <= marker <= 0xD8):
                out.extend(bytes([0xFF, marker]))
                continue
            if pos + 2 > n:
                break
            seg_len = struct.unpack_from(">H", raw, pos)[0]
            if seg_len < 2 or pos + seg_len > n:
                out.extend(raw[ff_start:])
                break
            # Strip APP1-APP15 (0xE1-0xEF) and COM (0xFE); keep APP0 (JFIF), DQT, DHT, SOF, DRI
            if not (0xE1 <= marker <= 0xEF or marker == 0xFE):
                out.extend(b"\xff")
                out.append(marker)
                out.extend(raw[pos : pos + seg_len])
            pos += seg_len
        return bytes(out)

    if fmt == "png":
        out = bytearray(raw[:8])
        pos = 8
        n = len(raw)
        while pos + 12 <= n:
            clen = struct.unpack_from(">I", raw, pos)[0]
            ctype = raw[pos + 4 : pos + 8]
            chunk_end = pos + 12 + clen
            if chunk_end > n:
                break
            if ctype in _PNG_SAFE_CHUNKS:
                out.extend(raw[pos:chunk_end])
            pos = chunk_end
        return bytes(out)

    if fmt == "webp":
        body = bytearray()
        pos = 12
        n = len(raw)
        while pos + 8 <= n:
            cid = raw[pos : pos + 4]
            clen = struct.unpack_from("<I", raw, pos + 4)[0]
            cdata_end = pos + 8 + clen
            if cdata_end > n:
                break
            pad = clen & 1
            if cid in (b"EXIF", b"XMP "):
                pos = cdata_end + pad
                continue
            chunk = bytearray(raw[pos : cdata_end + pad])
            if cid == b"VP8X" and len(chunk) >= 12:
                # Clear EXIF (bit 3 = 0x08) and XMP (bit 2 = 0x04) feature flags
                chunk[8] &= ~(0x08 | 0x04)
            body.extend(chunk)
            pos = cdata_end + pad
        riff_size = 4 + len(body)
        return b"RIFF" + struct.pack("<I", riff_size) + b"WEBP" + bytes(body)

    return raw
