import argparse
import os
import socket
import threading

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
    decode_response_packet,
    encode_ack_packet,
    encode_close_packet,
    encode_data_packet,
    encode_message_start,
    encode_open_packet,
)


class ServerInbox:
    def __init__(
        self, sock, server, drop_first=(), *, drop_data_index=None,
        drop_data_count=config.DEFAULT_DROP_DATA_COUNT, duplicate_data_index=None,
        corrupt_data_index=None, delay_data_index=None, delay_ms=config.DEFAULT_DELAY_MS,
        outage_after_data_index=None, outage_ms=config.DEFAULT_OUTAGE_MS,
        outage_permanent=False,
        loss_percent=config.DEFAULT_LOSS_PERCENT, seed=None,
    ):
        self.sock = sock
        self.server = server
        self.emulator = NetworkEmulator(
            sock, "client", drop_first, drop_data_index=drop_data_index,
            drop_data_count=drop_data_count, duplicate_data_index=duplicate_data_index,
            corrupt_data_index=corrupt_data_index,
            delay_data_index=delay_data_index, delay_ms=delay_ms,
            outage_after_data_index=outage_after_data_index, outage_ms=outage_ms,
            outage_permanent=outage_permanent,
            loss_percent=loss_percent, seed=seed,
        )
        self.ready = threading.Condition()
        self.stop = threading.Event()
        self.drain_on_exit = False
        self.awaiting_ack = config.NO_ACK_NUMBER
        self.awaiting_data_index = None
        self.ack_received = False
        self.last_response = config.NO_ACK_NUMBER
        self.expected_response = None
        self.response_received = False

    def __enter__(self):
        self.sock.settimeout(config.RECEIVE_POLL_SECONDS)
        self.thread = threading.Thread(target=self.receive, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.drain_on_exit = exc_type is None
        self.stop.set()
        self.thread.join()

    def receive(self):
        while not self.stop.is_set() or (
            self.drain_on_exit and self.emulator.has_delayed_packets()
        ):
            self.emulator.flush_delayed()
            try:
                reply, address = self.sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
            except (socket.timeout, ConnectionResetError):
                continue

            if address != self.server:
                continue

            try:
                ack = decode_ack_packet(reply)
            except ValueError:
                self.receive_response(reply)
            else:
                with self.ready:
                    if ack == self.awaiting_ack:
                        self.emulator.acknowledge_data(self.awaiting_data_index)
                        self.ack_received = True
                        self.ready.notify_all()

    def receive_response(self, reply):
        try:
            sequence, request, kind, size = decode_response_packet(reply)
        except ValueError:
            return

        with self.ready:
            if (
                sequence == self.last_response + 1
                and (request, kind, size) == self.expected_response
            ):
                self.last_response = sequence
                self.response_received = True
                self.emulator.sendto(encode_ack_packet(sequence), self.server)

                if request == self.awaiting_ack:
                    self.ack_received = True

                self.ready.notify_all()
            elif self.last_response != config.NO_ACK_NUMBER:
                self.emulator.sendto(encode_ack_packet(self.last_response), self.server)

    def expect_response(self, request, kind, size):
        with self.ready:
            self.expected_response = (request, kind, size)
            self.response_received = False

    def wait_for_response(self, timeout_seconds):
        with self.ready:
            return self.ready.wait_for(lambda: self.response_received, timeout_seconds)

    def send_with_retry(
        self, packet, sequence, timeout_seconds, max_attempts, *, data_index=None
    ):
        with self.ready:
            self.awaiting_ack = sequence
            self.awaiting_data_index = data_index
            self.ack_received = False

        for attempt in range(1, max_attempts + 1):
            self.emulator.sendto(packet, self.server, data_index=data_index)
            print(f"Sent packet {sequence}, attempt {attempt}/{max_attempts}")

            with self.ready:
                if self.ready.wait_for(lambda: self.ack_received, timeout_seconds):
                    print(f"ACK {sequence} received")
                    return True

            print(f"Timeout waiting for ACK {sequence}")

        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-ip", required=True)
    parser.add_argument("--server-port", type=int, required=True)
    parser.add_argument("--timeout-ms", type=int, default=config.DEFAUDEFAULT_TIMEOUT_MS)
    parser.add_argument("--max-attempts", type=int, default=config.DEFAULT_MAX_ATTEMPTS)
    parser.add_argument("--payload-size",type=int,default=config.DEFAULT_PAYLOAD_SIZE_BYTES)
    parser.add_argument(
        "--drop-first", action="append", choices=config.EMULATOR_PACKET_TYPES, default=[]
    )
    parser.add_argument(
        "--drop-data-index", type=int, help="Select the DATA index to drop in each message"
    )
    parser.add_argument(
        "--drop-data-count", type=int, default=config.DEFAULT_DROP_DATA_COUNT,
        help="Number of initial sends to drop for the selected DATA index",
    )
    parser.add_argument(
        "--duplicate-data-index", type=int,
        help="Duplicate the first forwarded packet at this DATA index in each message",
    )
    parser.add_argument(
        "--corrupt-data-index", type=int,
        help="Corrupt one bit on the first forwarded send at this DATA index in each message",
    )
    parser.add_argument(
        "--delay-data-index", type=int,
        help="Delay the first forwarded packet at this DATA index in each message",
    )
    parser.add_argument(
        "--delay-ms", type=int, default=config.DEFAULT_DELAY_MS,
        help="Delay in milliseconds for the selected DATA packet",
    )
    add_outage_arguments(parser)
    add_random_loss_arguments(parser)
    args = parser.parse_args()
    outage = outage_options(parser, args)
    random_loss = random_loss_options(parser, args)
    if args.drop_data_index is not None and args.drop_data_index < 1:
        parser.error("--drop-data-index must be positive")
    if args.drop_data_count < 0:
        parser.error("--drop-data-count must be nonnegative")
    if args.duplicate_data_index is not None and args.duplicate_data_index < 1:
        parser.error("--duplicate-data-index must be positive")
    if args.corrupt_data_index is not None and args.corrupt_data_index < 1:
        parser.error("--corrupt-data-index must be positive")
    if args.delay_data_index is not None and args.delay_data_index < 1:
        parser.error("--delay-data-index must be positive")
    if args.delay_ms < 0:
        parser.error("--delay-ms must be nonnegative")
    if not config.MIN_PAYLOAD_SIZE_BYTES <= args.payload_size <= config.MAX_PAYLOAD_SIZE_BYTES:
        parser.error("--payload-size must be between 64 and 1024 bytes")
    if args.timeout_ms <= 0 or args.max_attempts <= 0:
        parser.error("--timeout-ms and --max-attempts must be positive")
    server = (socket.gethostbyname(args.server_ip), args.server_port)
    timeout_seconds = args.timeout_ms / 1000
    
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock, ServerInbox(
        sock, server, args.drop_first, drop_data_index=args.drop_data_index,
        drop_data_count=args.drop_data_count, duplicate_data_index=args.duplicate_data_index,
        corrupt_data_index=args.corrupt_data_index,
        delay_data_index=args.delay_data_index, delay_ms=args.delay_ms,
        **outage,
        **random_loss,
    ) as inbox:
        sequence = config.INITIAL_SEQUENCE_NUMBER
        open_packet = encode_open_packet(sequence)
        if not inbox.send_with_retry(open_packet, sequence, timeout_seconds, args.max_attempts):
            raise SystemExit("Failed to open connection")

        sequence += 1
        while True:
            try:
                line = input("> ")
            except EOFError:
                line = "exit"

            if line == "exit":
                close_packet = encode_close_packet(sequence)
                if not inbox.send_with_retry(
                    close_packet, sequence, timeout_seconds, args.max_attempts
                ):
                    raise SystemExit("Failed to close connection")
                break
            
            command, _, argument = line.partition(" ")
            filename = None

            try:
                if command == "text":
                    data = argument.encode(config.TEXT_ENCODING)
                elif command == "file":
                    if not argument:
                        print("Usage: file <path>")
                        continue

                    filename = os.path.basename(argument)
                    with open(argument, "rb") as source_file:
                        data = source_file.read(config.MAX_FILE_BYTES + 1)

                    if not 1 <= len(data) <= config.MAX_FILE_BYTES:
                        raise ValueError("File must contain 1 byte to 5 MiB")
                else:
                    print("Usage: text <message>, file <path> or exit")
                    continue

                start_packet = encode_message_start(
                    len(data), sequence, filename, payload_size=args.payload_size
                )
            except (OSError, ValueError) as exc:
                print(f"Cannot send message: {exc}")
                continue
            
            if not inbox.send_with_retry(
                start_packet, sequence, timeout_seconds, args.max_attempts
            ):
                raise SystemExit(f"Transfer failed for MESSAGE_START {sequence}")
            sequence += 1

            kind = config.MESSAGE_TYPE_TEXT if filename is None else config.MESSAGE_TYPE_FILE
            payload_size = args.payload_size
            for data_index, offset in enumerate(
                range(0, len(data), payload_size), start=1
            ):
                chunk = data[offset:offset + payload_size]
                if offset + len(chunk) == len(data):
                    inbox.expect_response(sequence, kind, len(data))

                packet = encode_data_packet(chunk, sequence)
                if not inbox.send_with_retry(
                    packet, sequence, timeout_seconds, args.max_attempts,
                    data_index=data_index,
                ):
                    raise SystemExit(f"Transfer failed for DATA {sequence}")
                sequence += 1

            if not inbox.wait_for_response(timeout_seconds * (args.max_attempts + 1)):
                raise SystemExit("Server response timed out")

            message_type = "text" if filename is None else "file"
            print(f"Server received {message_type} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
