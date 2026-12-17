"""Run under macos/local-server.sb. UDP connect selects a destination without sending data."""
import errno
import socket

with socket.create_connection(("127.0.0.1", 8899), timeout=2):
    print("loopback TCP connected")

for family, address in [(socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")]:
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect((address, 443))
        except PermissionError as error:
            if error.errno != errno.EPERM:
                raise
            print(f"{family.name} denied with EPERM")
        else:
            raise RuntimeError(f"Missing network restriction for {family.name}")
