import struct

import config
from checksum import internet_checksum

HEADER = struct.Struct(config.PACKET_HEADER_FORMAT)


def encode_data_packet(payload, sequence):
    payload_length = len(payload)
    if not config.MIN_MESSAGE_BYTES <= payload_length <= config.DEFAULT_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size")

    header_fields = (
        config.PACKET_TYPE_DATA,
        sequence,
        config.NO_ACK_NUMBER,
        payload_length,
    )
    header = HEADER.pack(*header_fields, 0)
    checksum = internet_checksum(header + payload)
    return HEADER.pack(*header_fields, checksum) + payload


def decode_data_packet(packet):
    if len(packet) < HEADER.size:
        raise ValueError("Incomplete header")

    packet_type, sequence, ack, payload_length, checksum = HEADER.unpack_from(packet)
    if packet_type != config.PACKET_TYPE_DATA:
        raise ValueError("Unexpected packet type")

    payload = packet[HEADER.size:]
    if payload_length != len(payload):
        raise ValueError("Payload length mismatch")
    if not config.MIN_MESSAGE_BYTES <= payload_length <= config.DEFAULT_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size")

    header = HEADER.pack(packet_type, sequence, ack, payload_length, 0)
    if internet_checksum(header + payload) != checksum:
        raise ValueError("Checksum mismatch")

    return sequence, payload