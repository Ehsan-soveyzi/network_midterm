import threading

import config
from protocol import HEADER


class NetworkEmulator:
    def __init__(
        self, sock, side, drop_first, *, drop_data_index=None,
        drop_data_count=config.DEFAULT_DROP_DATA_COUNT, drop_ack_data_index=None,
        duplicate_data_index=None, duplicate_ack_data_index=None,
        corrupt_data_index=None, corrupt_ack_data_index=None,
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
        self.indexed_faults = (
            ("CORRUPT", {
                config.PACKET_TYPE_DATA: corrupt_data_index,
                config.PACKET_TYPE_ACK: corrupt_ack_data_index,
            }, {}),
            ("DUPLICATE", {
                config.PACKET_TYPE_DATA: duplicate_data_index,
                config.PACKET_TYPE_ACK: duplicate_ack_data_index,
            }, {}),
        )
        self.lock = threading.Lock()

    def sendto(self, packet, address, *, data_index=None):
        packet_type, sequence, ack, _, _ = HEADER.unpack_from(packet)
        is_ack = packet_type == config.PACKET_TYPE_ACK
        packet_number = ack if is_ack else sequence
        packet_name = "ack" if is_ack else "data"
        target, drop_limit = self.index_drop_rules.get(packet_type, (None, 0))
        key = (address, packet_type)
        action = None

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
                    dropped = packet_name

            if dropped is not None:
                action = "DROP"
                packet_name = dropped
            elif data_index is not None:
                for fault, targets, applied in self.indexed_faults:
                    if (
                        data_index == targets.get(packet_type)
                        and packet_number > applied.get(key, config.NO_ACK_NUMBER)
                    ):
                        applied[key] = packet_number
                        action = fault
                        break

        if action is None:
            return self.sock.sendto(packet, address)
        if action == "DROP":
            sent = len(packet)
        elif action == "CORRUPT":
            damaged = bytearray(packet)
            # The last byte belongs to the DATA payload or the empty ACK's checksum.
            damaged[-1] ^= 0x01
            sent = self.sock.sendto(damaged, address)
        else:
            sent = self.sock.sendto(packet, address)
            self.sock.sendto(packet, address)

        index_detail = "" if data_index is None else f" data_index={data_index}"
        print(
            f"[EMULATOR][{self.side}] {action} {packet_name.upper()} "
            f"seq={sequence} ack={ack}{index_detail}"
        )
        return sent
