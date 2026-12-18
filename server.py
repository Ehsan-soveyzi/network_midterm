import argparse
import os
import socket
import time

import config
from emulator import (
    NetworkEmulator,
    add_outage_arguments,
    add_random_fault_arguments,
    outage_options,
    random_fault_options,
)
from event_log import configure_logging, log_received, logger, packet_summary
from protocol import (
    decode_ack_packet,
    decode_message_start,
    decode_transfer_packet,
    encode_ack_packet,
    encode_response_packet,
)


def retry_responses(emulator, responses, closed_clients, timeout_seconds, max_attempts):
    now = time.monotonic()

    for address, (sequence, packet, attempts, deadline) in list(responses.items()):
        if now < deadline:
            continue

        if attempts:
            logger.warning(
                "TIMEOUT type=RESPONSE seq=%d waiting_for=ACK attempt=%d", sequence, attempts
            )
        if attempts >= max_attempts:
            del responses[address]
            closed_clients.add(address)
            logger.error(
                "TRANSFER_FAILED type=RESPONSE seq=%d peer=%s:%d reason=retry limit",
                sequence, *address,
            )
            continue

        logger.info("ATTEMPT %s attempt=%d/%d", packet_summary(packet), attempts + 1, max_attempts)
        emulator.sendto(packet, address)
        responses[address] = (
            sequence, packet, attempts + 1, time.monotonic() + timeout_seconds
        )


def save_received_file(filename, data):
    destination = os.path.join(config.RECEIVED_DIR, filename)
    output = open(destination, "xb")
    try:
        with output:
            output.write(data)
    except OSError:
        os.unlink(destination)
        raise
    
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("--log-file", default=config.SERVER_LOG_FILE, help="Server log file path")
    parser.add_argument("--timeout-ms", type=int, default=config.DEFAUDEFAULT_TIMEOUT_MS)
    parser.add_argument("--max-attempts", type=int, default=config.DEFAULT_MAX_ATTEMPTS)
    parser.add_argument("--drop-first", action="append", choices=config.EMULATOR_PACKET_TYPES, default=[])
    parser.add_argument("--drop-ack-data-index", type=int,)
    parser.add_argument(
        "--duplicate-ack-data-index", type=int,
        help="Duplicate the first forwarded ACK for this DATA index in each message",
    )
    parser.add_argument(
        "--corrupt-ack-data-index", type=int,
        help="Corrupt one bit in the first forwarded ACK for this DATA index in each message",
    )
    parser.add_argument(
        "--delay-ack-data-index", type=int,
        help="Delay the first forwarded ACK for this DATA index in each message",
    )
    parser.add_argument(
        "--delay-ms", type=int, default=config.DEFAULT_DELAY_MS,
        help="Delay in milliseconds for the selected ACK",
    )
    add_outage_arguments(parser)
    add_random_fault_arguments(parser)
    args = parser.parse_args()
    outage = outage_options(parser, args)
    random_faults = random_fault_options(parser, args)
    if args.drop_ack_data_index is not None and args.drop_ack_data_index < 1:
        parser.error("--drop-ack-data-index must be positive")
    if args.duplicate_ack_data_index is not None and args.duplicate_ack_data_index < 1:
        parser.error("--duplicate-ack-data-index must be positive")
    if args.corrupt_ack_data_index is not None and args.corrupt_ack_data_index < 1:
        parser.error("--corrupt-ack-data-index must be positive")
    if args.delay_ack_data_index is not None and args.delay_ack_data_index < 1:
        parser.error("--delay-ack-data-index must be positive")
    if args.delay_ms < 0:
        parser.error("--delay-ms must be nonnegative")
    if args.timeout_ms <= 0 or args.max_attempts <= 0:
        parser.error("--timeout-ms and --max-attempts must be positive")
    try:
        configure_logging("SERVER", args.log_file)
    except OSError as exc:
        parser.exit(2, f"Cannot open log file: {exc}\n")
    timeout_seconds = args.timeout_ms / 1000
    os.makedirs(config.RECEIVED_DIR, exist_ok=True)
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((config.LOOPBACK_IP,args.port))
        emulator = NetworkEmulator(
            sock, "server", args.drop_first, drop_ack_data_index=args.drop_ack_data_index,
            duplicate_ack_data_index=args.duplicate_ack_data_index,
            corrupt_ack_data_index=args.corrupt_ack_data_index,
            delay_ack_data_index=args.delay_ack_data_index, delay_ms=args.delay_ms,
            **outage,
            **random_faults,
        )
        sock.settimeout(min(config.RECEIVE_POLL_SECONDS, timeout_seconds))
        responses = {}
        next_response = {}
        logger.info("LISTENING on %s:%d", config.LOOPBACK_IP, args.port)
        last_accepted = {}
        pending = {}
        closed_clients = set()

        try:
            while True:
                emulator.flush_delayed()
                retry_responses(
                    emulator, responses, closed_clients, timeout_seconds, args.max_attempts
                )

                try:
                    data, address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                except (socket.timeout, ConnectionResetError):
                    continue

                log_received(data, address)
                try:
                    ack = decode_ack_packet(data)
                except ValueError:
                    pass
                else:
                    response = responses.get(address)
                    if response is not None and ack == response[0]:
                        del responses[address]
                        logger.info("TRANSFER_SUCCESS type=RESPONSE ack=%d peer=%s:%d", ack, *address)
                    else:
                        logger.info("IGNORED_ACK ack=%d peer=%s:%d", ack, *address)
                    continue
                last_ack, last_data_index = last_accepted.get(
                    address, (config.NO_ACK_NUMBER, None)
                )

                try:
                    packet_type, sequence, payload = decode_transfer_packet(data)
                    if sequence == last_ack + 1:
                        data_index = None
                        if address in closed_clients:
                            raise ValueError("Connection is already closed")
                        if address in responses:
                            raise ValueError("Confirm previous RESPONSE first")
                        if packet_type == config.PACKET_TYPE_OPEN:
                            if last_ack != config.NO_ACK_NUMBER:
                                raise ValueError("Connection is already open")
                            logger.info("CONNECTION_OPEN peer=%s:%d", *address)
                        elif last_ack == config.NO_ACK_NUMBER:
                            raise ValueError("Receive OPEN before transferring a message")
                        elif packet_type == config.PACKET_TYPE_CLOSE:
                            if address in pending:
                                raise ValueError("Current message is incomplete")
                            closed_clients.add(address)
                            logger.info("CONNECTION_CLOSED peer=%s:%d", *address)
                        elif packet_type == config.PACKET_TYPE_MESSAGE_START:
                            if address in pending:
                                raise ValueError("Current message is incomplete")

                            size, filename, payload_size = decode_message_start(payload)
                            if filename is not None:
                                destination = os.path.join(config.RECEIVED_DIR, filename)
                                if os.path.lexists(destination):
                                    raise FileExistsError(f"Destination already exists: {filename}")
                            pending[address] = (size, filename,payload_size, bytearray())
                            logger.info(
                                "TRANSFER_START kind=%s bytes=%d payload_size=%d peer=%s:%d",
                                "TEXT" if filename is None else "FILE", size, payload_size, *address,
                            )
                        else:
                            if address not in pending:
                                raise ValueError("Receive MESSAGE_START before DATA")

                            size, filename,payload_size, buffer = pending[address]
                            remaining = size - len(buffer)
                            expected_chunk_size = min(payload_size, remaining)

                            if len(payload) != expected_chunk_size:
                                raise ValueError("Unexpected DATA payload size")

                            data_index = len(buffer) // payload_size + 1
                            if len(payload) < remaining:
                                buffer.extend(payload)
                            else:
                                complete = buffer + payload

                                if filename is None:
                                    message = complete.decode(config.TEXT_ENCODING)
                                    print(f"{address[0]}:{address[1]} > {message}")
                                else:
                                    save_received_file(filename, complete)
                                    logger.info("FILE_SAVED name=%r bytes=%d", filename, size)
                                logger.info(
                                    "TRANSFER_DELIVERED kind=%s bytes=%d request_seq=%d peer=%s:%d",
                                    "TEXT" if filename is None else "FILE", size, sequence, *address,
                                )
                                response_sequence = next_response.get(
                                    address, config.INITIAL_SEQUENCE_NUMBER
                                )
                                kind = (
                                    config.MESSAGE_TYPE_TEXT if filename is None
                                    else config.MESSAGE_TYPE_FILE
                                )
                                reply = encode_response_packet(
                                    response_sequence, sequence, kind, size
                                )
                                responses[address] = (response_sequence, reply, 0, 0.0)
                                next_response[address] = response_sequence + 1
                                del pending[address]
                        last_ack, last_data_index = sequence, data_index
                        last_accepted[address] = (last_ack, last_data_index)
                    else:
                        event = "DUPLICATE" if sequence <= last_ack else "OUT_OF_ORDER"
                        logger.info("%s %s last_accepted=%d", event, packet_summary(data), last_ack)
                except (ValueError,OSError) as exc:
                    logger.warning("REJECTED %s reason=%s", packet_summary(data), exc)

                if last_ack != config.NO_ACK_NUMBER:
                    emulator.sendto(
                        encode_ack_packet(last_ack), address, data_index=last_data_index
                    )
        except KeyboardInterrupt:
            logger.info("SERVER_STOPPED")


if __name__ == "__main__":
    # print("hello world!")
    main()
