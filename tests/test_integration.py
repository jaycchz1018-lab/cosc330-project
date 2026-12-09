import os
import unittest
from pathlib import Path
from unittest.mock import patch

from shared.integration import EventRecorder, load_lua_config


ROOT = Path(__file__).resolve().parents[1]


class LuaConfigTests(unittest.TestCase):
    def test_part_configs_read_environment_and_values(self):
        with patch.dict(
            os.environ,
            {
                "SERVICE_SOCKET_PATH": "/tmp/cosc330-menu.sock",
                "TRANSFER_SERVER_HOST": "10.0.0.12",
                "S3_BUCKET": "cosc330-test-bucket",
                "AWS_REGION": "us-west-2",
            },
        ):
            service = load_lua_config(
                ROOT / "part2-systemd" / "service_config.lua"
            )
            transfer = load_lua_config(
                ROOT / "part3-sockets" / "transfer_config.lua"
            )
            s3 = load_lua_config(ROOT / "part4-s3" / "s3_config.lua")

        self.assertEqual(service["socket_path"], "/tmp/cosc330-menu.sock")
        self.assertEqual(service["max_fibonacci_n"], 46)
        self.assertEqual(transfer["server_host"], "10.0.0.12")
        self.assertEqual(transfer["port"], 5000)
        self.assertEqual(s3["bucket"], "cosc330-test-bucket")
        self.assertEqual(s3["region"], "us-west-2")


class EventRecorderTests(unittest.TestCase):
    def test_persists_event_type_and_json_details(self):
        class FakeResult:
            def consume(self):
                return None

        class FakeSession:
            def __enter__(self):
                return self

            def __exit__(self, exception_type, exception, traceback):
                return False

            def run(self, query, **parameters):
                self.query = query
                self.parameters = parameters
                return FakeResult()

        class FakeDriver:
            def __init__(self):
                self.fake_session = FakeSession()

            def verify_connectivity(self):
                return None

            def session(self, database):
                self.database = database
                return self.fake_session

            def close(self):
                return None

        driver = FakeDriver()
        with patch.dict(
            os.environ,
            {
                "NEO4J_URI": "bolt://localhost:7687",
                "NEO4J_USERNAME": "neo4j",
                "NEO4J_PASSWORD": "test-password",
            },
        ), patch("shared.integration.GraphDatabase.driver", return_value=driver):
            with EventRecorder() as recorder:
                recorder.record("file_transfer_received", size_bytes=12)

        self.assertEqual(driver.fake_session.parameters["event_type"], "file_transfer_received")
        self.assertEqual(
            driver.fake_session.parameters["details_json"], '{"size_bytes": 12}'
        )


if __name__ == "__main__":
    unittest.main()
