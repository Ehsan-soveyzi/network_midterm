import struct

import config
from checksum import internet_checksum

HEADER = struct.Struct(config.PACKET_HEADER_FORMAT)
MESSAGE_METADATA = struct.Struct(config.MESSAGE_METADATA_FORMAT)
RESPONSE_METADATA = struct.Struct(config.RESPONSE_METADATA_FORMAT)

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
    if not config.MIN_MESSAGE_BYTES <= len(payload) <= config.MAX_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size")
    return _encode_packet(config.PACKET_TYPE_DATA, sequence, config.NO_ACK_NUMBER, payload)


def encode_message_start(
    total_size, sequence, filename=None, payload_size=config.DEFAULT_PAYLOAD_SIZE_BYTES
):
    if not config.MIN_PAYLOAD_SIZE_BYTES <= payload_size <= config.MAX_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size setting")

    if filename is None:
        kind = config.MESSAGE_TYPE_TEXT
        name_bytes = b""
    else:
        kind = config.MESSAGE_TYPE_FILE
        name_bytes = filename.encode(config.TEXT_ENCODING)

    payload = MESSAGE_METADATA.pack(kind, total_size, payload_size) + name_bytes
    decode_message_start(payload)
    return _encode_packet(
        config.PACKET_TYPE_MESSAGE_START, sequence, config.NO_ACK_NUMBER, payload
    )
    
def decode_message_start(payload):
    if len(payload) < MESSAGE_METADATA.size:
        raise ValueError("Incomplete MESSAGE_START")

    kind, total_size, payload_size = MESSAGE_METADATA.unpack_from(payload)
    if not config.MIN_PAYLOAD_SIZE_BYTES <= payload_size <= config.MAX_PAYLOAD_SIZE_BYTES:
        raise ValueError("Invalid DATA payload size setting")
    
    name_bytes = payload[MESSAGE_METADATA.size:]

    if kind == config.MESSAGE_TYPE_TEXT and not name_bytes:
        filename = None
        max_size = config.MAX_TEXT_MESSAGE_BYTES
    elif kind == config.MESSAGE_TYPE_FILE:
        if not 1 <= len(name_bytes) <= config.MAX_FILENAME_BYTES:
            raise ValueError("Invalid filename length")

        filename = name_bytes.decode(config.TEXT_ENCODING)
        if filename in (".", "..") or any(
            char in filename for char in ("/", "\\", ":", "\x00")
        ):
            raise ValueError("Invalid filename")

        max_size = config.MAX_FILE_BYTES
    else:
        raise ValueError("Invalid message type or metadata")

    if not config.MIN_MESSAGE_BYTES <= total_size <= max_size:
        raise ValueError("Invalid message size")

    return total_size, filename, payload_size



def decode_transfer_packet(packet):
    packet_type, sequence, _, payload = _decode_packet(packet)

    if packet_type not in (config.PACKET_TYPE_MESSAGE_START, config.PACKET_TYPE_DATA, config.PACKET_TYPE_OPEN, config.PACKET_TYPE_CLOSE):
        raise ValueError("Unexpected packet type")
    
    if packet_type in (config.PACKET_TYPE_OPEN,config.PACKET_TYPE_CLOSE) and payload:
        raise ValueError("OPEN and CLOSE packet must have an empty payload")
    
    if packet_type == config.PACKET_TYPE_DATA:
        if not config.MIN_MESSAGE_BYTES <= len(payload) <= config.MAX_PAYLOAD_SIZE_BYTES:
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


# method for OPEN packet type handeling
def encode_open_packet(sequence):
    return _encode_packet(
        config.PACKET_TYPE_OPEN, sequence, config.NO_ACK_NUMBER, b""
    )
    
# method for CLOSE packet type exit    
def encode_close_packet(sequence):
    return _encode_packet(
        config.PACKET_TYPE_CLOSE, sequence, config.NO_ACK_NUMBER, b""
    )


# method for handeling response
def encode_response_packet(sequence, request_sequence, kind, received_size):
    payload = RESPONSE_METADATA.pack(kind, received_size)
    return _encode_packet(
        config.PACKET_TYPE_RESPONSE, sequence, request_sequence, payload
    )


def decode_response_packet(packet):
    packet_type, sequence, request_sequence, payload = _decode_packet(packet)

    if packet_type != config.PACKET_TYPE_RESPONSE or len(payload) != RESPONSE_METADATA.size:
        raise ValueError("Invalid RESPONSE packet")
    if min(sequence, request_sequence) < config.INITIAL_SEQUENCE_NUMBER:
        raise ValueError("Invalid RESPONSE sequence")

    kind, received_size = RESPONSE_METADATA.unpack(payload)
    if kind == config.MESSAGE_TYPE_TEXT:
        max_size = config.MAX_TEXT_MESSAGE_BYTES
    elif kind == config.MESSAGE_TYPE_FILE:
        max_size = config.MAX_FILE_BYTES
    else:
        raise ValueError("Invalid RESPONSE message type")

    if not config.MIN_MESSAGE_BYTES <= received_size <= max_size:
        raise ValueError("Invalid RESPONSE message size")

    return sequence, request_sequence, kind, received_size
