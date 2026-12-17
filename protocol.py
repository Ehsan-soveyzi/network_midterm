import struct

import config
from checksum import internet_checksum

HEADER = struct.Struct(config.PACKET_HEADER_FORMAT)
MESSAGE_SIZE = struct.Struct(config.MESSAGE_SIZE_FORMAT)

def _encode_packet(packet_type, sequence, ack, payload):
    fields = (packet_type, sequence, ack, len(payload))
    header = HEADER.pack(*fields, 0)
    checksum = internet_checksum(header + payload)
    return HEADER.pack(*fields, checksum) + payload


def _decode_packet(packet):
    if len(packet) < HEADER.size:
        raise ValueError("Incomplete header")

    packet_type, sequence, ack, payload_length, checksum = HEADER.unpack_from(packet)
    payload = packet[HEADER.size:]

    if len(payload) != payload_length:
        raise ValueError("Payload length mismatch")

    header = HEADER.pack(packet_type, sequence, ack, payload_length, 0)
    if internet_checksum(header + payload) != checksum:
        raise ValueError("Checksum mismatch")

    return packet_type, sequence, ack, payload


def encode_data_packet(payload, sequence):
    if not config.MIN_MESSAGE_BYTES <= len(payload) <= config.DEFAULT_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size")
    return _encode_packet(config.PACKET_TYPE_DATA, sequence, config.NO_ACK_NUMBER, payload)


def encode_message_start(total_size, sequence):
    if not config.MIN_MESSAGE_BYTES <= total_size <= config.MAX_TEXT_MESSAGE_BYTES:
        raise ValueError("Invalid text message size")

    payload = MESSAGE_SIZE.pack(total_size)
    return _encode_packet(
        config.PACKET_TYPE_MESSAGE_START, sequence, config.NO_ACK_NUMBER, payload
    )


def decode_message_size(payload):
    if len(payload) != MESSAGE_SIZE.size:
        raise ValueError("Invalid MESSAGE_START payload")

    (total_size,) = MESSAGE_SIZE.unpack(payload)
    if not config.MIN_MESSAGE_BYTES <= total_size <= config.MAX_TEXT_MESSAGE_BYTES:
        raise ValueError("Invalid text message size")

    return total_size


def decode_transfer_packet(packet):
    packet_type, sequence, _, payload = _decode_packet(packet)

    if packet_type not in (config.PACKET_TYPE_MESSAGE_START, config.PACKET_TYPE_DATA):
        raise ValueError("Expected MESSAGE_START or DATA packet")

    if packet_type == config.PACKET_TYPE_DATA:
        if not config.MIN_MESSAGE_BYTES <= len(payload) <= config.DEFAULT_PAYLOAD_SIZE_BYTES:
            raise ValueError("Invalid DATA payload size")

    return packet_type, sequence, payload


def decode_data_packet(packet):
    packet_type, sequence, payload = decode_transfer_packet(packet)
    if packet_type != config.PACKET_TYPE_DATA:
        raise ValueError("Expected DATA packet")
    return sequence, payload


def encode_ack_packet(ack_number):
    return _encode_packet(config.PACKET_TYPE_ACK, ack_number, ack_number, b"")


def decode_ack_packet(packet):
    packet_type, _, ack, payload = _decode_packet(packet)
    if packet_type != config.PACKET_TYPE_ACK or payload or ack < config.INITIAL_SEQUENCE_NUMBER:
        raise ValueError("Invalid ACK packet")
    return ack