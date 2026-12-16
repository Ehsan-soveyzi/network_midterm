"""Shared constants for the phase-one RUDP project."""

# Local UDP and command-line interface
LOOPBACK_IP = "127.0.0.1"
RECEIVE_BUFFER_SIZE_BYTES = 2048 # this number must be greater than payload_size + header_size(i consider that be a power of 2)
TEXT_ENCODING = "utf-8"

# Single-packet text message limits
MIN_MESSAGE_BYTES = 1
DEFAULT_PAYLOAD_SIZE_BYTES = 1024
