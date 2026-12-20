"""Regression tests for video length, portrait orientation and upload errors."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import UploadFile, HTTPException
from media_limits import save_upload, MAX_BYTES, MAX_SECONDS
import vision


class VideoLimits(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def make_clip(self, seconds):
        source = self.folder / "original.mp4"
        writer = vision.ff.write_frames(str(source), (64, 96), fps=1)
        writer.send(None)
        try:
            for _ in range(seconds):
                writer.send(bytes(64 * 96 * 3))
        finally:
            writer.close()
        return source

    def upload(self, source):
        with source.open("rb") as stream:
            return save_upload(
                UploadFile(stream, size=source.stat().st_size), self.folder / "test"
            )

    def test_over_two_minutes(self):
        path, mime = self.upload(self.make_clip(122))
        self.assertEqual(mime, "video/mp4")
        # Test the entire writer loop without benchmarking the neural networks.
        with patch.object(vision, "detect", return_value=[]):
            vision.analyze(path, True)
        output = vision.cv.VideoCapture(path + ".mp4")
        try:
            self.assertEqual([output.get(i) for i in (3, 4, 7)], [64, 96, 122])
        finally:
            output.release()

    def test_too_long(self):
        with self.assertRaises(HTTPException) as error:
            self.upload(self.make_clip(MAX_SECONDS + 1))
        self.assertEqual(error.exception.status_code, 413)
        self.assertFalse((self.folder / "test.mp4").exists())

    def test_invalid(self):
        f = self.folder / "invalid.mp4"
        f.write_bytes(b"invalid")
        with self.assertRaises(HTTPException) as error:
            self.upload(f)
        self.assertEqual(error.exception.status_code, 415)

    def test_size(self):
        with self.assertRaises(HTTPException) as error:
            save_upload(UploadFile(None, size=MAX_BYTES + 1), self.folder / "test")
        self.assertEqual(error.exception.status_code, 413)


if __name__ == "__main__":
    unittest.main()
