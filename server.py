import argparse
import os
import socket
import time

import config
from emulator import (
    NetworkEmulator,
    add_outage_arguments,
    add_random_loss_arguments,
    outage_options,
    random_loss_options,
)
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

        if attempts >= max_attempts:
            del responses[address]
            closed_clients.add(address)
            print(f"Response {sequence} failed for {address}")
            continue

        emulator.sendto(packet, address)
        print(f"Sent RESPONSE {sequence}, attempt {attempts + 1}/{max_attempts}")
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
    add_random_loss_arguments(parser)
    args = parser.parse_args()
    outage = outage_options(parser, args)
    random_loss = random_loss_options(parser, args)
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
            **random_loss,
        )
        sock.settimeout(min(config.RECEIVE_POLL_SECONDS, timeout_seconds))
        responses = {}
        next_response = {}
        print(f"Listening on {config.LOOPBACK_IP}:{args.port}")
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

                try:
                    ack = decode_ack_packet(data)
                except ValueError:
                    pass
                else:
                    response = responses.get(address)
                    if response is not None and ack == response[0]:
                        del responses[address]
                        print(f"RESPONSE {ack} acknowledged by {address}")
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
                            print(f"Connection opened from {address}")
                        elif last_ack == config.NO_ACK_NUMBER:
                            raise ValueError("Receive OPEN before transferring a message")
                        elif packet_type == config.PACKET_TYPE_CLOSE:
                            if address in pending:
                                raise ValueError("Current message is incomplete")
                            closed_clients.add(address)
                            print(f"Connection closed from {address}")
                        elif packet_type == config.PACKET_TYPE_MESSAGE_START:
                            if address in pending:
                                raise ValueError("Current message is incomplete")

                            size, filename, payload_size = decode_message_start(payload)
                            if filename is not None:
                                destination = os.path.join(config.RECEIVED_DIR, filename)
                                if os.path.lexists(destination):
                                    raise FileExistsError(f"Destination already exists: {filename}")
                            pending[address] = (size, filename,payload_size, bytearray())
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
                                    print(f"Saved {filename} ({size} bytes)")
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
                        print(f"Ignored packet {sequence}, last accepted: {last_ack}")
                except (ValueError,OSError) as exc:
                    print(f"Discarded packet: {exc}")

                if last_ack != config.NO_ACK_NUMBER:
                    emulator.sendto(
                        encode_ack_packet(last_ack), address, data_index=last_data_index
                    )
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    # print("hello world!")
    main()
