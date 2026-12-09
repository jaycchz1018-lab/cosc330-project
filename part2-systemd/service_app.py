import math
import signal
import socket
import stat
import sys
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from shared.integration import EventRecorder, load_lua_config


MAX_REQUEST_SIZE = 256


def _number(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Inputs must be finite numbers")
    return number


def _result_number(value):
    if not math.isfinite(value):
        raise ValueError("Calculation result is outside the supported numeric range")
    return value


def calculate_request(request, max_fibonacci_n):
    fields = request.split("|")
    operation = fields[0]

    if operation == "add" and len(fields) == 3:
        left, right = (_number(value) for value in fields[1:])
        result = _result_number(left + right)
        details = {"operation": operation, "left": left, "right": right}
        response = f"OK|{result:.17g}\n"
    elif operation == "fibonacci" and len(fields) == 2:
        n = int(fields[1])
        if not 0 <= n <= max_fibonacci_n:
            raise ValueError(f"n must be between 0 and {max_fibonacci_n}")
        previous, result = 0, 1
        for _ in range(n):
            previous, result = result, previous + result
        details = {"operation": operation, "n": n}
        response = f"OK|{previous}\n"
    elif operation == "degrees_to_radians" and len(fields) == 2:
        degrees = _number(fields[1])
        radians = _result_number(math.radians(degrees))
        details = {"operation": operation, "degrees": degrees, "radians": radians}
        response = f"OK|{radians:.17g}\n"
    elif operation == "circle" and len(fields) == 2:
        radius = _number(fields[1])
        if radius < 0:
            raise ValueError("Radius cannot be negative")
        area = _result_number(math.pi * radius * radius)
        circumference = _result_number(2 * math.pi * radius)
        details = {
            "operation": operation,
            "radius": radius,
            "area": area,
            "circumference": circumference,
        }
        response = f"OK|{area:.17g}|{circumference:.17g}\n"
    else:
        raise ValueError("Unknown operation or invalid argument count")

    return response, details


def _read_request(connection):
    request = bytearray()
    while b"\n" not in request:
        chunk = connection.recv(MAX_REQUEST_SIZE + 1 - len(request))
        if not chunk:
            raise ValueError("Request ended before its newline")
        request.extend(chunk)
        if len(request) > MAX_REQUEST_SIZE:
            raise ValueError("Request is too large")

    if request.count(b"\n") != 1 or request[-1] != ord("\n"):
        raise ValueError("Send exactly one newline-terminated request")
    try:
        return request[:-1].decode("ascii")
    except UnicodeDecodeError as error:
        raise ValueError("Request must contain ASCII text") from error


def handle_connection(connection, recorder, max_fibonacci_n):
    try:
        request = _read_request(connection)
        response, details = calculate_request(request, max_fibonacci_n)
    except ValueError as error:
        recorder.record("shell_request_rejected", error=str(error))
        response = f"ERR|{str(error).replace('|', '/').replace(chr(10), ' ')}\n"
    else:
        recorder.record("shell_calculation", **details)
        print(f"Menu request: {request} -> {response.rstrip()}", flush=True)
    connection.sendall(response.encode("ascii"))


def _remove_stale_socket(socket_path):
    try:
        mode = socket_path.lstat().st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(mode):
        raise FileExistsError(f"Refusing to replace non-socket path: {socket_path}")
    socket_path.unlink()


def main():
    config = load_lua_config(Path(__file__).with_name("service_config.lua"))
    socket_path = Path(str(config["socket_path"]))
    max_fibonacci_n = int(config["max_fibonacci_n"])
    if max_fibonacci_n < 0:
        raise ValueError("max_fibonacci_n cannot be negative")

    socket_path.parent.mkdir(parents=True, exist_ok=True)
    _remove_stale_socket(socket_path)
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda _signum, _frame: stop_event.set())
    signal.signal(signal.SIGINT, lambda _signum, _frame: stop_event.set())

    with EventRecorder() as recorder:
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            listener.bind(str(socket_path))
            socket_path.chmod(0o666)
            listener.listen()
            listener.settimeout(1)
            recorder.record("shell_service_started", socket_path=str(socket_path))
            print(f"COSC330 menu service listening at {socket_path}", flush=True)

            while not stop_event.is_set():
                try:
                    connection, _ = listener.accept()
                except socket.timeout:
                    continue
                with connection:
                    connection.settimeout(5)
                    try:
                        handle_connection(connection, recorder, max_fibonacci_n)
                    except OSError as error:
                        print(f"Menu client disconnected: {error}", flush=True)
        finally:
            listener.close()
            try:
                socket_path.unlink()
            except FileNotFoundError:
                pass
            recorder.record("shell_service_stopped")


if __name__ == "__main__":
    main()
