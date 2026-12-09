import socket
import tempfile
import threading
import unittest
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "part3-sockets"))

import transfer


class TransferTests(unittest.TestCase):
    def test_sends_and_receives_file_with_acknowledgement(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            source = directory / "source.bin"
            destination = directory / "received.bin"
            contents = bytes(range(256)) * 1024
            source.write_bytes(contents)
            sender, receiver = socket.socketpair()
            errors = []

            def receive():
                try:
                    self.assertEqual(
                        transfer.receive_file(receiver, destination, len(contents)),
                        len(contents),
                    )
                except Exception as error:
                    errors.append(error)
                finally:
                    receiver.close()

            thread = threading.Thread(target=receive)
            thread.start()
            with sender:
                self.assertEqual(
                    transfer.send_file(sender, source, len(contents)), len(contents)
                )
            thread.join(timeout=5)

            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(destination.read_bytes(), contents)

    def test_sends_empty_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            source = directory / "empty.bin"
            destination = directory / "received.bin"
            source.touch()
            sender, receiver = socket.socketpair()
            thread = threading.Thread(
                target=transfer.receive_file,
                args=(receiver, destination, 0),
            )
            thread.start()
            with sender:
                self.assertEqual(transfer.send_file(sender, source, 0), 0)
            thread.join(timeout=5)
            receiver.close()

            self.assertFalse(thread.is_alive())
            self.assertEqual(destination.read_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
