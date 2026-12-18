import logging
import sys

import config
from protocol import HEADER


logger = logging.getLogger("rudp")
logger.addHandler(logging.NullHandler())
PACKET_NAMES = {number: name.upper() for name, number in config.EMULATOR_PACKET_TYPES.items()}
CONSOLE_EVENTS = {
    "TX",
    "RX",
    "[EMULATOR]",
    "LISTENING",
    "CONNECTION_OPEN",
    "CONNECTION_CLOSED",
    "SERVER_STOPPED",
    "FILE_SAVED",
    "TRANSFER_SUCCESS",
    "DUPLICATE",
    "OUT_OF_ORDER",
    "UNEXPECTED",
}


def _show_in_console(record):
    if record.levelno >= logging.WARNING:
        return True
    event, _, _ = record.getMessage().partition(" ")
    return event in CONSOLE_EVENTS


def configure_logging(side, path):
    formatter = logging.Formatter(
        f"%(asctime)s.%(msecs)03d [{side}] %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(path, encoding=config.TEXT_ENCODING)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.addFilter(_show_in_console)
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    for handler in (console_handler, file_handler):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def packet_summary(packet):
    if len(packet) < HEADER.size:
        return f"type=UNKNOWN seq=- ack=- packet_bytes={len(packet)}"
    packet_type, sequence, ack, payload_size, _ = HEADER.unpack_from(packet)
    name = PACKET_NAMES.get(packet_type, str(packet_type))
    return f"type={name} seq={sequence} ack={ack} payload_bytes={payload_size}"


def log_received(packet, address):
    logger.info("RX %s peer=%s:%d", packet_summary(packet), *address)
