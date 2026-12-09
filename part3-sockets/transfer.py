import os
import struct
import tempfile
from pathlib import Path


HEADER_SIZE = 8
CHUNK_SIZE = 64 * 1024


def read_exact(connection, length):
    chunks = []
    remaining = length
    while remaining:
        chunk = connection.recv(min(CHUNK_SIZE, remaining))
        if not chunk:
            raise ConnectionError("Connection closed before the transfer completed")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def send_file(connection, source, max_file_size):
    source = Path(source)
    with source.open("rb") as input_file:
        size = os.fstat(input_file.fileno()).st_size
        if size > max_file_size:
            raise ValueError(f"File exceeds the {max_file_size}-byte transfer limit")

        connection.sendall(struct.pack("!Q", size))
        remaining = size
        while remaining:
            chunk = input_file.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                raise OSError("Input file changed or ended during transfer")
            connection.sendall(chunk)
            remaining -= len(chunk)

    acknowledgement = read_exact(connection, 2)
    if acknowledgement != b"OK":
        raise ConnectionError("Server did not acknowledge the completed transfer")
    return size


def receive_file(connection, destination, max_file_size):
    size = struct.unpack("!Q", read_exact(connection, HEADER_SIZE))[0]
    if size > max_file_size:
        raise ValueError(f"File exceeds the {max_file_size}-byte transfer limit")

    destination = Path(destination)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            delete=False,
        ) as output_file:
            temporary_path = Path(output_file.name)
            remaining = size
            while remaining:
                chunk = read_exact(connection, min(CHUNK_SIZE, remaining))
                output_file.write(chunk)
                remaining -= len(chunk)
            output_file.flush()
            os.fsync(output_file.fileno())

        os.replace(temporary_path, destination)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass

    connection.sendall(b"OK")
    return size
