#!/usr/bin/env python3
"""Unit and integration tests for media_safety.py, check_integrity.py media guards, and research.py archive-media."""
from __future__ import annotations

import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import check_integrity as ci  # noqa: E402
import media_safety as ms  # noqa: E402


def _make_tiff_with_gps(*, endian: str = "<", gps_tag: int = 0x0002) -> bytes:
    """Synthesize a minimal valid TIFF with IFD0 -> GPSInfoIFDPointer (0x8825) -> GPSLatitude/Longitude."""
    hdr = b"II" if endian == "<" else b"MM"
    hdr += struct.pack(endian + "HI", 42, 8)
    # IFD0 at offset 8: 1 entry (12 bytes) + 2-byte count + 4-byte next_ifd = 18 bytes -> GPS IFD at offset 26
    ifd0 = struct.pack(endian + "H", 1)
    ifd0 += struct.pack(endian + "HHII", 0x8825, 4, 1, 26)
    ifd0 += struct.pack(endian + "I", 0)
    # GPS IFD at offset 26: 1 entry with gps_tag (0x0002 = Lat or 0x0004 = Lon)
    gps_ifd = struct.pack(endian + "H", 1)
    gps_ifd += struct.pack(endian + "HHII", gps_tag, 5, 3, 0)
    gps_ifd += struct.pack(endian + "I", 0)
    return hdr + ifd0 + gps_ifd


def _make_minimal_jpeg(*, extra_segments: bytes = b"") -> bytes:
    """Minimal syntactically valid JPEG (SOI + APP0 + optional APP1 + SOS + EOI)."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sos = b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00" + b"\x00"
    return b"\xff\xd8" + app0 + extra_segments + sos + b"\xff\xd9"


def _png_chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def _make_minimal_png(*, extra_chunks: bytes = b"") -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    idat = _png_chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    iend = _png_chunk(b"IEND", b"")
    return sig + ihdr + extra_chunks + idat + iend


def _make_minimal_webp(*, exif: bytes | None = None, xmp: bytes | None = None) -> bytes:
    flags = (0x08 if exif else 0) | (0x04 if xmp else 0)
    vp8x_data = struct.pack("<I", flags) + b"\x00\x00\x00" + b"\x00\x00\x00"
    chunks = bytearray()
    chunks.extend(b"VP8X" + struct.pack("<I", len(vp8x_data)) + vp8x_data)
    vp8_data = b"\x00\x00\x00\x00"
    chunks.extend(b"VP8 " + struct.pack("<I", len(vp8_data)) + vp8_data)
    if exif:
        chunks.extend(b"EXIF" + struct.pack("<I", len(exif)) + exif + (b"\x00" if len(exif) & 1 else b""))
    if xmp:
        chunks.extend(b"XMP " + struct.pack("<I", len(xmp)) + xmp + (b"\x00" if len(xmp) & 1 else b""))
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WEBP" + bytes(chunks)


class TestMediaSafety(unittest.TestCase):
    def test_magic_byte_detection_and_mismatch(self) -> None:
        self.assertIsNone(ms.check_magic_bytes(_make_minimal_jpeg(), ".jpg"))
        self.assertIsNone(ms.check_magic_bytes(_make_minimal_png(), ".png"))
        self.assertIsNone(ms.check_magic_bytes(_make_minimal_webp(), ".webp"))
        self.assertIsNone(ms.check_magic_bytes(b"GIF89a\x01\x00\x01\x00", ".gif"))
        self.assertIsNone(ms.check_magic_bytes(b"%PDF-1.7\n", ".pdf"))
        self.assertIsNone(ms.check_magic_bytes(_make_tiff_with_gps(), ".tif"))

        # HTML error page masquerading as JPEG
        html_err = ms.check_magic_bytes(b"<!DOCTYPE html><html><body>403 Forbidden</body></html>", ".jpg")
        self.assertIsNotNone(html_err)
        self.assertIn("HTML/error page", html_err)

        # JSON response masquerading as PNG
        json_err = ms.check_magic_bytes(b'{"error": "rate limited"}', ".png")
        self.assertIsNotNone(json_err)
        self.assertIn("JSON", json_err)

        # PNG saved as .jpg
        mismatch = ms.check_magic_bytes(_make_minimal_png(), ".jpg")
        self.assertIsNotNone(mismatch)
        self.assertIn("mismatch", mismatch.lower())

        # Empty file
        empty_err = ms.check_magic_bytes(b"", ".jpg")
        self.assertIsNotNone(empty_err)
        self.assertIn("Empty", empty_err)

    def test_jpeg_exif_and_xmp_gps_detection_and_stripping(self) -> None:
        # Clean JPEG has no GPS
        clean_jpg = _make_minimal_jpeg()
        self.assertIsNone(ms.has_gps_metadata(clean_jpg))

        # Little-endian EXIF GPS (latitude) AND big-endian EXIF GPS (longitude only!)
        for endian, tag in (("<", 0x0002), (">", 0x0004)):
            exif_payload = b"Exif\x00\x00" + _make_tiff_with_gps(endian=endian, gps_tag=tag)
            app1 = b"\xff\xe1" + struct.pack(">H", len(exif_payload) + 2) + exif_payload
            jpg = _make_minimal_jpeg(extra_segments=app1)
            self.assertIn("EXIF GPS", ms.has_gps_metadata(jpg) or "")
            stripped = ms.strip_image_metadata(jpg)
            self.assertIsNone(ms.check_magic_bytes(stripped, ".jpg"))
            self.assertIsNone(ms.has_gps_metadata(stripped))

        # XMP GPS in JPEG APP1
        xmp_payload = b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta exif:GPSLatitude='41,52.8N'/>"
        app1_xmp = b"\xff\xe1" + struct.pack(">H", len(xmp_payload) + 2) + xmp_payload
        jpg_xmp = _make_minimal_jpeg(extra_segments=app1_xmp)
        self.assertIn("XMP GPS", ms.has_gps_metadata(jpg_xmp) or "")
        stripped_xmp = ms.strip_image_metadata(jpg_xmp)
        self.assertIsNone(ms.has_gps_metadata(stripped_xmp))

    def test_png_exif_itxt_ztxt_gps_detection_and_stripping(self) -> None:
        self.assertIsNone(ms.has_gps_metadata(_make_minimal_png()))

        # PNG eXIf chunk
        png_exif = _make_minimal_png(extra_chunks=_png_chunk(b"eXIf", _make_tiff_with_gps()))
        self.assertIn("EXIF GPS", ms.has_gps_metadata(png_exif) or "")
        stripped = ms.strip_image_metadata(png_exif)
        self.assertIsNone(ms.check_magic_bytes(stripped, ".png"))
        self.assertIsNone(ms.has_gps_metadata(stripped))

        # PNG compressed zTXt XMP chunk
        ztxt_data = b"XML:com.adobe.xmp\x00\x00" + zlib.compress(b"<rdf exif:GPSLongitude='87,37.9W'/>")
        png_ztxt = _make_minimal_png(extra_chunks=_png_chunk(b"zTXt", ztxt_data))
        self.assertIn("Compressed XMP GPS", ms.has_gps_metadata(png_ztxt) or "")
        self.assertIsNone(ms.has_gps_metadata(ms.strip_image_metadata(png_ztxt)))

    def test_webp_exif_and_xmp_gps_detection_and_stripping(self) -> None:
        self.assertIsNone(ms.has_gps_metadata(_make_minimal_webp()))

        wp_exif = _make_minimal_webp(exif=_make_tiff_with_gps())
        self.assertIn("EXIF GPS", ms.has_gps_metadata(wp_exif) or "")
        stripped = ms.strip_image_metadata(wp_exif)
        self.assertIsNone(ms.check_magic_bytes(stripped, ".webp"))
        self.assertIsNone(ms.has_gps_metadata(stripped))
        # Verify VP8X EXIF/XMP bits are cleared
        self.assertEqual(stripped[20] & 0x0C, 0)

        wp_xmp = _make_minimal_webp(xmp=b"<xmp exif:GPSPosition='41.8, -87.6'/>")
        self.assertIn("XMP GPS", ms.has_gps_metadata(wp_xmp) or "")
        self.assertIsNone(ms.has_gps_metadata(ms.strip_image_metadata(wp_xmp)))

    def test_check_integrity_blocks_html_as_jpg_and_gps_photos(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "documents").mkdir()
            (root / "documents/fake_scan.jpg").write_bytes(b"<html><body>Cloudflare Turnstile</body></html>")
            exif_payload = b"Exif\x00\x00" + _make_tiff_with_gps()
            app1 = b"\xff\xe1" + struct.pack(">H", len(exif_payload) + 2) + exif_payload
            (root / "documents/home_photo.jpg").write_bytes(_make_minimal_jpeg(extra_segments=app1))

            errors: list[str] = []
            ci._check_media_and_annotations(root, {}, {}, {}, errors)
            self.assertTrue(any("fake_scan.jpg" in e and "HTML/error page" in e for e in errors), errors)
            self.assertTrue(any("home_photo.jpg" in e and "EXIF GPS" in e for e in errors), errors)

    def test_archive_media_rejects_html_and_strips_gps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "people.json").write_text("[]", encoding="utf-8")
            (root / "sources.json").write_text("{}", encoding="utf-8")
            (root / "site.json").write_text("{}", encoding="utf-8")

            bad_in = root / "bad.jpg"
            bad_in.write_bytes(b"<!DOCTYPE html><html>403</html>")
            proc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "--data", str(root), "archive-media", "--input", str(bad_in), "--out", "documents/bad.jpg"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0, f"Expected HTML payload rejection, got: {proc.stdout}")
            self.assertFalse((root / "documents/bad.jpg").exists())

            # Valid JPEG with EXIF GPS -> archived & GPS stripped (works on both macOS/sips and Linux)
            exif_payload = b"Exif\x00\x00" + _make_tiff_with_gps()
            app1 = b"\xff\xe1" + struct.pack(">H", len(exif_payload) + 2) + exif_payload
            good_jpg = root / "with_gps.jpg"
            good_jpg.write_bytes(_make_minimal_jpeg(extra_segments=app1))
            proc2 = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "--data", str(root), "archive-media", "--input", str(good_jpg), "--out", "documents/clean.jpg"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(proc2.returncode, 0, f"archive-media failed: {proc2.stdout}")
            out_file = root / "documents/clean.jpg"
            self.assertTrue(out_file.is_file())
            self.assertIsNone(ms.has_gps_metadata(out_file))


if __name__ == "__main__":
    unittest.main()
