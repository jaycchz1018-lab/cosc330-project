import socket
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "part2-systemd"))

from service_app import calculate_request, handle_connection


class FakeRecorder:
    def __init__(self):
        self.events = []

    def record(self, event_type, **details):
        self.events.append((event_type, details))


class ServiceAppTests(unittest.TestCase):
    def test_calculates_menu_operations(self):
        add_response, add_details = calculate_request("add|20|22", 46)
        fibonacci_response, _ = calculate_request("fibonacci|10", 46)
        radians_response, _ = calculate_request("degrees_to_radians|180", 46)
        circle_response, _ = calculate_request("circle|2", 46)

        self.assertEqual(add_response, "OK|42\n")
        self.assertEqual(add_details["operation"], "add")
        self.assertEqual(fibonacci_response, "OK|55\n")
        self.assertAlmostEqual(float(radians_response[3:]), 3.141592653589793)
        self.assertEqual(circle_response, "OK|12.566370614359172|12.566370614359172\n")

    def test_rejects_out_of_range_fibonacci_and_unknown_operation(self):
        for request in ("fibonacci|47", "divide|10|2"):
            with self.subTest(request=request), self.assertRaises(ValueError):
                calculate_request(request, 46)

    def test_connection_returns_result_and_records_calculation(self):
        client, service = socket.socketpair()
        recorder = FakeRecorder()
        thread = threading.Thread(
            target=handle_connection,
            args=(service, recorder, 46),
        )
        thread.start()
        with client:
            client.sendall(b"degrees_to_radians|180\n")
            response = client.recv(256)
        thread.join(timeout=5)
        service.close()

        self.assertFalse(thread.is_alive())
        self.assertTrue(response.startswith(b"OK|"))
        self.assertEqual(recorder.events[0][0], "shell_calculation")


if __name__ == "__main__":
    unittest.main()
