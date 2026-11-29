#!/usr/bin/env python3
"""Claude Code hook: forwards every hook event to the Swarm Control dashboard.
Never blocks or fails the agent: if the dashboard isn't running, it exits silently."""
import os, socket, sys

CONNECT_TIMEOUT = 0.01   # <=1 tick (~15ms) on Windows when port is down; <1ms on POSIX
IO_TIMEOUT = 0.35        # read/write timeout once connected to localhost

def main():
    try:
        body = sys.stdin.buffer.read()
        port = int(os.environ.get("SWARM_PORT", "7777"))
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(CONNECT_TIMEOUT)
            s.connect(("127.0.0.1", port))
            s.settimeout(IO_TIMEOUT)
            header = (
                f"POST /api/event HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                f"Content-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii")
            s.sendall(header + body)
            s.recv(256)
    except Exception:
        pass
    sys.exit(0)

if __name__ == "__main__":
    main()
