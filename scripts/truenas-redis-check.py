#!/usr/bin/env python3
"""Read/seed one synthetic Redis key, only through the local QEMU test port."""
import argparse
import hashlib
import json
import socket

KEY = b"truenas-trial:synthetic-note"
VALUE = b"DONNEE FICTIVE - TrueNAS Compose Git - 2026-10-12"


def command(*args):
    payload = b"*%d\r\n" % len(args)
    for arg in args:
        payload += b"$%d\r\n" % len(arg) + arg + b"\r\n"
    with socket.create_connection(("127.0.0.1", 16379), timeout=5) as connection:
        connection.sendall(payload)
        with connection.makefile("rb") as stream:
            line = stream.readline()
            if line.startswith(b"+"):
                return line[1:-2]
            if line == b"$-1\r\n":
                return None
            if line.startswith(b"$"):
                size = int(line[1:-2])
                data = stream.read(size)
                if len(data) != size or stream.read(2) != b"\r\n":
                    raise RuntimeError("Incomplete Redis response")
                return data
            raise RuntimeError(f"Unexpected Redis response: {line!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", action="store_true", help="Create the test key only if absent")
    args = parser.parse_args()
    if command(b"PING") != b"PONG":
        raise RuntimeError("Redis did not answer PONG")
    if args.seed and command(b"SET", KEY, VALUE, b"NX") != b"OK":
        raise RuntimeError("Test key already exists; refusing to overwrite")
    value = command(b"GET", KEY)
    if value != VALUE:
        raise RuntimeError("Persistent test value is missing or different")
    info = command(b"INFO", b"persistence").decode()
    fields = dict(line.split(":", 1) for line in info.splitlines() if ":" in line)
    if fields.get("aof_enabled") != "1" or fields.get("aof_last_write_status") != "ok":
        raise RuntimeError("AOF persistence is not enabled and healthy")
    print(json.dumps({"endpoint": "127.0.0.1:16379", "key": KEY.decode(),
                      "value": value.decode(), "sha256": hashlib.sha256(value).hexdigest(),
                      "aof_enabled": True, "aof_last_write_status": "ok"}, indent=2))


if __name__ == "__main__":
    main()
