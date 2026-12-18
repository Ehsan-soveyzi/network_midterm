import argparse
import socket
import config
from protocol import decode_message_start, decode_transfer_packet, encode_ack_packet
import os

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
    args = parser.parse_args()
    os.makedirs(config.RECEIVED_DIR, exist_ok=True)
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((config.LOOPBACK_IP,args.port))
        print(f"Listening on {config.LOOPBACK_IP}:{args.port}")
        last_ack_by_client = {}
        pending = {}
        closed_clients = set()

        try:
            while True:
                data, address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                last_ack = last_ack_by_client.get(address, config.NO_ACK_NUMBER)

                try:
                    packet_type, sequence, payload = decode_transfer_packet(data)
                    if sequence == last_ack + 1:
                        if address in closed_clients:
                            raise ValueError("Connection is already closed")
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

                                del pending[address]
                        last_ack = sequence
                        last_ack_by_client[address] = last_ack
                    else:
                        print(f"Ignored packet {sequence}, last accepted: {last_ack}")
                except (ValueError,OSError) as exc:
                    print(f"Discarded packet: {exc}")

                if last_ack != config.NO_ACK_NUMBER:
                    sock.sendto(encode_ack_packet(last_ack), address)
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    # print("hello world!")
    main()
