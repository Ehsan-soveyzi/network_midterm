import random
import threading
import time

import config
from event_log import PACKET_NAMES, logger
from protocol import HEADER


def add_random_fault_arguments(parser):
    parser.add_argument(
        "--loss-percent", type=float, default=config.DEFAULT_LOSS_PERCENT,
    )
    for fault in ("corrupt", "delay", "duplicate"):
        parser.add_argument(
            f"--{fault}-percent", type=float, default=config.DEFAULT_FAULT_PERCENT,
        )
    parser.add_argument("--seed", type=int)


def random_fault_options(parser, args):
    percentages = {
        "loss_percent": args.loss_percent,
        "corrupt_percent": args.corrupt_percent,
        "delay_percent": args.delay_percent,
        "duplicate_percent": args.duplicate_percent,
    }
    for option, percentage in percentages.items():
        if not 0 <= percentage <= 100:
            parser.error(f"--{option.replace('_', '-')} must be between 0 and 100")
    if args.delay_percent and args.delay_ms <= 0:
        parser.error("--delay-percent requires a positive --delay-ms")
    return {**percentages, "seed": args.seed}


def add_outage_arguments(parser):
    parser.add_argument("--outage-after-data-index", type=int)
    duration = parser.add_mutually_exclusive_group()
    duration.add_argument("--outage-ms", type=int, default=config.DEFAULT_OUTAGE_MS)
    duration.add_argument("--outage-permanent", action="store_true")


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
        corrupt_percent=config.DEFAULT_FAULT_PERCENT,
        delay_percent=config.DEFAULT_FAULT_PERCENT,
        duplicate_percent=config.DEFAULT_FAULT_PERCENT,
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
        self.outage_after_data_index = outage_after_data_index
        self.outage_ms = outage_ms
        self.outage_permanent = outage_permanent
        self.outage_started = False
        self.outage_until = None
        self.loss_probability = loss_percent / 100
        self.random_faults = tuple(
            (fault, percent / 100)
            for fault, percent in (
                ("RANDOM_CORRUPT", corrupt_percent),
                ("RANDOM_DELAY", delay_percent),
                ("RANDOM_DUPLICATE", duplicate_percent),
            )
            if percent
        )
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
            logger.info("[EMULATOR] OUTAGE_START after_data_index=%d %s", data_index, duration)

    def _outage_active(self, now):
        if self.outage_until is None:
            return False
        if now < self.outage_until:
            return True
        self.outage_until = None
        logger.info("[EMULATOR] OUTAGE_END")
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
        if packet_type in (config.PACKET_TYPE_DATA, config.PACKET_TYPE_ACK):
            for fault, probability in self.random_faults:
                if self.random.random() < probability:
                    return fault
        return None

    def sendto(self, packet, address, *, data_index=None):
        packet_type, sequence, ack, payload_size, _ = HEADER.unpack_from(packet)
        is_ack = packet_type == config.PACKET_TYPE_ACK
        packet_number = ack if is_ack else sequence
        packet_name = PACKET_NAMES.get(packet_type, str(packet_type))
        index_detail = "" if data_index is None else f" data_index={data_index}"
        detail = f"type={packet_name} seq={sequence} ack={ack} payload_bytes={payload_size}{index_detail}"
        acknowledged_index = data_index if is_ack else None

        with self.lock:
            if self._outage_active(time.monotonic()):
                logger.info("[EMULATOR] OUTAGE_DROP %s", detail)
                return len(packet)

            action = self._pick_fault(packet_type, packet_number, address, data_index)
            fault = action.removeprefix("RANDOM_") if action else None
            if fault == "DROP":
                sent = len(packet)
            elif fault == "CORRUPT":
                damaged = bytearray(packet)
                # The last byte belongs to the DATA payload or the empty ACK's checksum.
                damaged[-1] ^= 0x01
                sent = self._send_datagram(damaged, address, detail)
            elif fault == "DELAY":
                send_at = time.monotonic() + self.delay_ms / 1000
                self.delayed_packets.append(
                    (send_at, bytes(packet), address, detail, acknowledged_index)
                )
                logger.info("[EMULATOR] %s %s delay_ms=%d", action, detail, self.delay_ms)
                return len(packet)
            else:
                sent = self._send_datagram(packet, address, detail)
                if fault == "DUPLICATE":
                    self._send_datagram(packet, address, detail)
                self.acknowledge_data(acknowledged_index)

            if action is not None:
                logger.info("[EMULATOR] %s %s", action, detail)
        return sent

    def _send_datagram(self, packet, address, detail):
        sent = self.sock.sendto(packet, address)
        logger.info("TX %s peer=%s:%d", detail, *address)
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
                    logger.info("[EMULATOR] OUTAGE_DROP %s", detail)
                    continue
                try:
                    self._send_datagram(packet, address, detail)
                except OSError as exc:
                    logger.warning("[EMULATOR] RELEASE_FAILED %s reason=%s", detail, exc)
                else:
                    logger.info("[EMULATOR] RELEASE %s", detail)
                    self.acknowledge_data(acknowledged_index)
