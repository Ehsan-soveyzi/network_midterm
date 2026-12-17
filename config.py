"""Shared constants for the phase-one RUDP project."""

# Local UDP and command-line interface
LOOPBACK_IP = "127.0.0.1"
# Receive a full IPv4 UDP datagram before checking protocol size limits.
RECEIVE_BUFFER_SIZE_BYTES = 64 * 1024
TEXT_ENCODING = "utf-8"

# Single-packet text message limits
MIN_MESSAGE_BYTES = 1
DEFAULT_PAYLOAD_SIZE_BYTES = 1024

# packet structure
PACKET_HEADER_FORMAT = "!HIIHH"
PACKET_TYPE_DATA = 1
PACKET_TYPE_ACK = 2
INITIAL_SEQUENCE_NUMBER = 1
NO_ACK_NUMBER = 0

CHECKSUM_WORD_BITS = 16
CHECKSUM_WORD_MASK = (1 << CHECKSUM_WORD_BITS) - 1

# timing
DEFAUDEFAULT_TIMEOUT_MS = 500
DEFAULT_MAX_ATTEMPTS = 10

# message
PACKET_TYPE_MESSAGE_START = 5
MESSAGE_SIZE_FORMAT = "!I"
MAX_TEXT_MESSAGE_BYTES = 64 * 1024
