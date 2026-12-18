import threading

import config
from protocol import HEADER


class NetworkEmulator:
    def __init__(self, sock, side, drop_first):
        self.sock = sock
        self.side = side
        self.drop_once = {
            config.EMULATOR_PACKET_TYPES[name]: name for name in drop_first
        }
        self.lock = threading.Lock()

    def sendto(self, packet, address):
        packet_type, sequence, ack, _, _ = HEADER.unpack_from(packet)

        with self.lock:
            dropped = self.drop_once.pop(packet_type, None)

        if dropped is not None:
            print(
                f"[EMULATOR][{self.side}] DROP {dropped.upper()} "
                f"seq={sequence} ack={ack}"
            )
            return len(packet)

        return self.sock.sendto(packet, address)