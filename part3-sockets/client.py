import socket
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from shared.integration import EventRecorder, load_lua_config
from transfer import send_file


def main():
    config = load_lua_config(Path(__file__).with_name("transfer_config.lua"))
    server_host = str(config["server_host"])
    port = int(config["port"])
    max_file_size = int(config["max_file_size"])
    input_file = Path(__file__).with_name(str(config["input_file"]))

    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if max_file_size < 0:
        raise ValueError("max_file_size cannot be negative")

    with EventRecorder() as recorder:
        try:
            with socket.create_connection((server_host, port), timeout=15) as connection:
                size = send_file(connection, input_file, max_file_size)
        except (ConnectionError, OSError, ValueError) as error:
            recorder.record(
                "file_transfer_failed",
                server_host=server_host,
                filename=input_file.name,
                error=str(error),
            )
            raise

        recorder.record(
            "file_transfer_sent",
            server_host=server_host,
            filename=input_file.name,
            size_bytes=size,
        )
        print(f"Sent {size} bytes from {input_file} to {server_host}:{port}")


if __name__ == "__main__":
    main()
