import socket
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from shared.integration import EventRecorder, load_lua_config
from transfer import receive_file


def main():
    config = load_lua_config(Path(__file__).with_name("transfer_config.lua"))
    bind_host = str(config["bind_host"])
    port = int(config["port"])
    max_file_size = int(config["max_file_size"])
    output_file = Path(__file__).with_name(str(config["output_file"]))

    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if max_file_size < 0:
        raise ValueError("max_file_size cannot be negative")

    with EventRecorder() as recorder:
        recorder.record("file_server_started", bind_host=bind_host, port=port)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind((bind_host, port))
                listener.listen()
                print(f"Listening on {bind_host}:{port}", flush=True)

                while True:
                    connection, peer = listener.accept()
                    with connection:
                        try:
                            size = receive_file(
                                connection, output_file, max_file_size
                            )
                        except (ConnectionError, OSError, ValueError) as error:
                            recorder.record(
                                "file_transfer_failed",
                                peer_address=peer[0],
                                error=str(error),
                            )
                            print(f"Transfer from {peer[0]} failed: {error}", flush=True)
                            continue

                    recorder.record(
                        "file_transfer_received",
                        peer_address=peer[0],
                        filename=output_file.name,
                        size_bytes=size,
                    )
                    print(
                        f"Saved {size} bytes from {peer[0]} to {output_file}",
                        flush=True,
                    )
        finally:
            recorder.record("file_server_stopped")


if __name__ == "__main__":
    main()
