import config


def internet_checksum(data):
    if len(data) % 2:
        data += b"\x00"

    total = 0
    for offset in range(0, len(data), 2):
        word = int.from_bytes(data[offset:offset + 2], "big")
        total += word

    while total >> config.CHECKSUM_WORD_BITS:
        total = (total & config.CHECKSUM_WORD_MASK) + (
            total >> config.CHECKSUM_WORD_BITS
        )

    return (~total) & config.CHECKSUM_WORD_MASK