import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "part4-s3"))

from s3_app import run_workflow


class FakePaginator:
    def __init__(self, client):
        self.client = client

    def paginate(self, Bucket):
        yield {
            "Contents": [{"Key": key} for key in self.client.objects]
        }


class FakeS3Client:
    def __init__(self):
        self.objects = {}

    def upload_file(self, filename, bucket, key):
        self.objects[key] = Path(filename).read_bytes()

    def get_paginator(self, operation_name):
        if operation_name != "list_objects_v2":
            raise AssertionError(f"Unexpected paginator: {operation_name}")
        return FakePaginator(self)

    def download_file(self, bucket, key, filename):
        Path(filename).write_bytes(self.objects[key])


class FakeRecorder:
    def __init__(self):
        self.events = []

    def record(self, event_type, **details):
        self.events.append((event_type, details))


class S3WorkflowTests(unittest.TestCase):
    def test_creates_uploads_lists_and_downloads_report(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = FakeS3Client()
            recorder = FakeRecorder()
            run_workflow(
                {
                    "bucket": "test-bucket",
                    "region": "us-east-1",
                    "object_key": "output.txt",
                    "source_file": "output.txt",
                    "download_file": "downloaded_output.txt",
                },
                recorder,
                client,
                Path(temporary_directory),
            )

            source = Path(temporary_directory) / "output.txt"
            downloaded = Path(temporary_directory) / "downloaded_output.txt"
            self.assertTrue(source.exists())
            self.assertEqual(source.read_bytes(), downloaded.read_bytes())
            self.assertEqual(client.objects["output.txt"], source.read_bytes())
            self.assertIn(
                "s3_upload_succeeded", [event_type for event_type, _ in recorder.events]
            )
            self.assertIn(
                "s3_download_succeeded",
                [event_type for event_type, _ in recorder.events],
            )


if __name__ == "__main__":
    unittest.main()
