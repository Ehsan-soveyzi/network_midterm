import argparse
import socket
import config 
from protocol import encode_data_packet,decode_ack_packet,encode_message_start,encode_open_packet,encode_close_packet
import time
import os

def send_with_retry(sock, server, packet, sequence, timeout_seconds, max_attempts):
    for attempt in range(1, max_attempts + 1):
        sock.settimeout(None)
        sock.sendto(packet, server)
        deadline = time.monotonic() + timeout_seconds
        print(f"Sent packet {sequence}, attempt {attempt}/{max_attempts}")

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            sock.settimeout(remaining)
            try:
                reply, server_address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
            except socket.timeout:
                break

            try:
                ack = decode_ack_packet(reply)
            except ValueError:
                continue

            if ack == sequence:
                print(f"ACK {sequence} received from {server_address}.")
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
    args = parser.parse_args()
    if not config.MIN_PAYLOAD_SIZE_BYTES <= args.payload_size <= config.MAX_PAYLOAD_SIZE_BYTES:
        parser.error("--payload-size must be between 64 and 1024 bytes")
    if args.timeout_ms <= 0 or args.max_attempts <= 0:
        parser.error("--timeout-ms and --max-attempts must be positive")
    server = (args.server_ip,args.server_port)
    timeout_seconds = args.timeout_ms / 1000
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sequence = config.INITIAL_SEQUENCE_NUMBER
        open_packet = encode_open_packet(sequence)
        if not send_with_retry(
            sock, server, open_packet, sequence, timeout_seconds, args.max_attempts
        ):
            raise SystemExit("Failed to open connection")

        sequence += 1
        while True:
            line = input("> ")
            if line == "exit":
                close_packet = encode_close_packet(sequence)
                if not send_with_retry(
                    sock, server, close_packet, sequence, timeout_seconds, args.max_attempts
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

                start_packet = encode_message_start(len(data), sequence, filename,payload_size=args.payload_size)
            except (OSError, ValueError) as exc:
                print(f"Cannot send message: {exc}")
                continue
            
            if not send_with_retry(
                sock, server, start_packet, sequence, timeout_seconds, args.max_attempts
            ):
                raise SystemExit(f"Transfer failed for MESSAGE_START {sequence}")
            sequence += 1

            payload_size = args.payload_size
            for offset in range(0, len(data), payload_size):
                chunk = data[offset:offset + payload_size]
                packet = encode_data_packet(chunk, sequence)
                if not send_with_retry(
                    sock, server, packet, sequence, timeout_seconds, args.max_attempts
                ):
                    raise SystemExit(f"Transfer failed for DATA {sequence}")
                sequence += 1


if __name__ == "__main__":
    main()
