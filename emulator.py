import random
import threading
import time

import config
from protocol import HEADER


def add_random_loss_arguments(parser):
    parser.add_argument(
        "--loss-percent", type=float, default=config.DEFAULT_LOSS_PERCENT,
        help="Random loss percentage for outgoing DATA, ACK and RESPONSE packets",
    )
    parser.add_argument("--seed", type=int, help="Seed for random packet loss")


def random_loss_options(parser, args):
    if not 0 <= args.loss_percent <= 100:
        parser.error("--loss-percent must be between 0 and 100")
    return {"loss_percent": args.loss_percent, "seed": args.seed}


def add_outage_arguments(parser):
    parser.add_argument(
        "--outage-after-data-index", type=int,
        help="Start a one-time outage after the ACK for this DATA index",
    )
    duration = parser.add_mutually_exclusive_group()
    duration.add_argument(
        "--outage-ms", type=int, default=config.DEFAULT_OUTAGE_MS,
        help="Duration of a temporary outage in milliseconds",
    )
    duration.add_argument(
        "--outage-permanent", action="store_true", help="Keep the outage active after it starts",
    )


def outage_options(parser, args):
    if args.outage_after_data_index is not None and args.outage_after_data_index < 1:
        parser.error("--outage-after-data-index must be positive")
    if args.outage_ms < 0:
        parser.error("--outage-ms must be nonnegative")
    if (args.outage_ms or args.outage_permanent) and args.outage_after_data_index is None:
        parser.error("An outage requires --outage-after-data-index")
    return {
        "outage_after_data_index": args.outage_after_data_index,
        "outage_ms": args.outage_ms,
        "outage_permanent": args.outage_permanent,
    }


class NetworkEmulator:
    def __init__(
        self, sock, side, drop_first, *, drop_data_index=None,
        drop_data_count=config.DEFAULT_DROP_DATA_COUNT, drop_ack_data_index=None,
        duplicate_data_index=None, duplicate_ack_data_index=None,
        corrupt_data_index=None, corrupt_ack_data_index=None,
        delay_data_index=None, delay_ack_data_index=None, delay_ms=config.DEFAULT_DELAY_MS,
        outage_after_data_index=None, outage_ms=config.DEFAULT_OUTAGE_MS,
        outage_permanent=False,
        loss_percent=config.DEFAULT_LOSS_PERCENT, seed=None,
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
            ("DELAY", {
                config.PACKET_TYPE_DATA: delay_data_index if delay_ms else None,
                config.PACKET_TYPE_ACK: delay_ack_data_index if delay_ms else None,
            }, {}),
            ("DUPLICATE", {
                config.PACKET_TYPE_DATA: duplicate_data_index,
                config.PACKET_TYPE_ACK: duplicate_ack_data_index,
            }, {}),
        )
        self.delay_ms = delay_ms
        self.delayed_packets = []
        self.packet_names = {number: name.upper() for name, number in config.EMULATOR_PACKET_TYPES.items()}
        self.outage_after_data_index = outage_after_data_index
        self.outage_ms = outage_ms
        self.outage_permanent = outage_permanent
        self.outage_started = False
        self.outage_until = None
        self.loss_probability = loss_percent / 100
        self.random = random.Random(seed)
        self.lock = threading.RLock()

    def acknowledge_data(self, data_index):
        if (
            data_index is None
            or data_index != self.outage_after_data_index
            or not (self.outage_ms or self.outage_permanent)
        ):
            return
        with self.lock:
            if self.outage_started:
                return
            self.outage_started = True
            if self.outage_permanent:
                self.outage_until = float("inf")
                duration = "permanent"
            else:
                self.outage_until = time.monotonic() + self.outage_ms / 1000
                duration = f"duration_ms={self.outage_ms}"
            print(f"[EMULATOR][{self.side}] OUTAGE_START after_data_index={data_index} {duration}")

    def _outage_active(self, now):
        if self.outage_until is None:
            return False
        if now < self.outage_until:
            return True
        self.outage_until = None
        print(f"[EMULATOR][{self.side}] OUTAGE_END")
        return False

    def _pick_fault(self, packet_type, packet_number, address, data_index):
        target, drop_limit = self.index_drop_rules.get(packet_type, (None, 0))
        key = (address, packet_type)
        dropped = self.drop_once.pop(packet_type, None) is not None
        if data_index is not None and data_index == target:
            last_number, drop_count = self.index_drop_progress.get(
                key, (config.NO_ACK_NUMBER, 0)
            )
            if packet_number > last_number:
                drop_count = 0
            if packet_number >= last_number and drop_count < drop_limit:
                self.index_drop_progress[key] = (packet_number, drop_count + 1)
                dropped = True

        if dropped:
            return "DROP"
        if data_index is not None:
            for fault, targets, applied in self.indexed_faults:
                if (
                    data_index == targets.get(packet_type)
                    and packet_number > applied.get(key, config.NO_ACK_NUMBER)
                ):
                    applied[key] = packet_number
                    return fault
        if (
            self.loss_probability
            and packet_type in config.RANDOM_LOSS_PACKET_TYPES
            and self.random.random() < self.loss_probability
        ):
            return "RANDOM_DROP"
        return None

    def sendto(self, packet, address, *, data_index=None):
        packet_type, sequence, ack, _, _ = HEADER.unpack_from(packet)
        is_ack = packet_type == config.PACKET_TYPE_ACK
        packet_number = ack if is_ack else sequence
        packet_name = self.packet_names.get(packet_type, str(packet_type))
        index_detail = "" if data_index is None else f" data_index={data_index}"
        detail = f"{packet_name} seq={sequence} ack={ack}{index_detail}"
        acknowledged_index = data_index if is_ack else None

        with self.lock:
            if self._outage_active(time.monotonic()):
                print(f"[EMULATOR][{self.side}] OUTAGE_DROP {detail}")
                return len(packet)

            action = self._pick_fault(packet_type, packet_number, address, data_index)
            if action in ("DROP", "RANDOM_DROP"):
                sent = len(packet)
            elif action == "CORRUPT":
                damaged = bytearray(packet)
                # The last byte belongs to the DATA payload or the empty ACK's checksum.
                damaged[-1] ^= 0x01
                sent = self.sock.sendto(damaged, address)
            elif action == "DELAY":
                send_at = time.monotonic() + self.delay_ms / 1000
                self.delayed_packets.append(
                    (send_at, bytes(packet), address, detail, acknowledged_index)
                )
                print(f"[EMULATOR][{self.side}] DELAY {detail} delay_ms={self.delay_ms}")
                return len(packet)
            else:
                sent = self.sock.sendto(packet, address)
                if action == "DUPLICATE":
                    self.sock.sendto(packet, address)
                self.acknowledge_data(acknowledged_index)

            if action is not None:
                print(f"[EMULATOR][{self.side}] {action} {detail}")
        return sent

    def has_delayed_packets(self):
        with self.lock:
            return bool(self.delayed_packets)

    def flush_delayed(self):
        with self.lock:
            now = time.monotonic()
            self._outage_active(now)
            while self.delayed_packets and self.delayed_packets[0][0] <= now:
                _, packet, address, detail, acknowledged_index = self.delayed_packets.pop(0)
                if self._outage_active(time.monotonic()):
                    print(f"[EMULATOR][{self.side}] OUTAGE_DROP {detail}")
                    continue
                try:
                    self.sock.sendto(packet, address)
                except OSError as exc:
                    print(f"[EMULATOR][{self.side}] RELEASE_FAILED {detail}: {exc}")
                else:
                    print(f"[EMULATOR][{self.side}] RELEASE {detail}")
                    self.acknowledge_data(acknowledged_index)
