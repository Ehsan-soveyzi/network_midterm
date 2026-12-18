import threading

import config
from protocol import HEADER


class NetworkEmulator:
    def __init__(
        self, sock, side, drop_first, *, drop_data_index=None,
        drop_data_count=config.DEFAULT_DROP_DATA_COUNT, drop_ack_data_index=None,
    ):
        self.sock = sock
        self.side = side
        self.drop_once = {
            config.EMULATOR_PACKET_TYPES[name]: name for name in drop_first
        }
        self.index_drop_rules = {
            config.PACKET_TYPE_DATA: (drop_data_index, drop_data_count),
            config.PACKET_TYPE_ACK: (drop_ack_data_index, 1),
        }
        self.index_drop_progress = {}
        self.lock = threading.Lock()

    def sendto(self, packet, address, *, data_index=None):
        packet_type, sequence, ack, _, _ = HEADER.unpack_from(packet)
        is_ack = packet_type == config.PACKET_TYPE_ACK
        packet_number = ack if is_ack else sequence
        target, drop_limit = self.index_drop_rules.get(packet_type, (None, 0))
        key = (address, packet_type)

        with self.lock:
            dropped = self.drop_once.pop(packet_type, None)
            if data_index is not None and data_index == target:
                last_number, drop_count = self.index_drop_progress.get(
                    key, (config.NO_ACK_NUMBER, 0)
                )
                if packet_number > last_number:
                    drop_count = 0
                if packet_number >= last_number and drop_count < drop_limit:
                    self.index_drop_progress[key] = (packet_number, drop_count + 1)
                    dropped = "ack" if is_ack else "data"

        if dropped is not None:
            index_detail = "" if data_index is None else f" data_index={data_index}"
            print(
                f"[EMULATOR][{self.side}] DROP {dropped.upper()} "
                f"seq={sequence} ack={ack}{index_detail}"
            )
            return len(packet)

        return self.sock.sendto(packet, address)
