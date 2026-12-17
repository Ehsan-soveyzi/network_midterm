import argparse
import socket
import config 
from protocol import encode_data_packet,decode_ack_packet
import time

def send_with_retry(sock, server, packet, sequence, timeout_seconds, max_attempts):
    for attempt in range(1, max_attempts + 1):
        sock.settimeout(None)
        sock.sendto(packet, server)
        deadline = time.monotonic() + timeout_seconds
        print(f"Sent DATA {sequence}, attempt {attempt}/{max_attempts}")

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
    args = parser.parse_args()
    if args.timeout_ms <= 0 or args.max_attempts <= 0:
        parser.error("--timeout-ms and --max-attempts must be positive")
    server = (args.server_ip,args.server_port)
    timeout_seconds = args.timeout_ms / 1000
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sequence = config.INITIAL_SEQUENCE_NUMBER
        while True:
            line = input("> ")
            if line == "exit":
                break
            
            command, _, message = line.partition(" ")
            if command != "text":
                print("Usage: text <message> or exit")
                continue
            
            data = message.encode(config.TEXT_ENCODING)
            min_payload_size = config.MIN_MESSAGE_BYTES
            default_payload_size = config.DEFAULT_PAYLOAD_SIZE_BYTES
            if not min_payload_size <= len(data) <= default_payload_size:
                print(f"Enter a message between {min_payload_size} and {default_payload_size} bytes.")
                continue
            packet = encode_data_packet(data,sequence)
            if not send_with_retry(sock,server,packet,sequence,timeout_seconds,args.max_attempts):
                raise SystemExit(f"Transfer failed for DATA {sequence}")
            sequence += 1
            # print(f"Send {len(data)} bytes")
            
if __name__ == "__main__":
    main()
    

    