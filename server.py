import argparse
import socket
import config
from protocol import decode_message_size, decode_transfer_packet, encode_ack_packet
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    args = parser.parse_args()
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((config.LOOPBACK_IP,args.port))
        print(f"Listening on {config.LOOPBACK_IP}:{args.port}")
        last_ack_by_client = {}
        message_source = None
        expected_size = None
        message_data = bytearray()

        try:
            while True:
                data, address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                last_ack = last_ack_by_client.get(address, config.NO_ACK_NUMBER)

                try:
                    packet_type, sequence, payload = decode_transfer_packet(data)
                    if sequence == last_ack + 1:
                        if packet_type == config.PACKET_TYPE_MESSAGE_START:
                            if address == message_source:
                                raise ValueError("Current message is incomplete")
                            expected_size = decode_message_size(payload)
                            message_source = address
                            message_data.clear()
                        else:
                            if address != message_source:
                                raise ValueError("Receive MESSAGE_START before DATA")

                            remaining = expected_size - len(message_data)
                            expected_chunk_size = min(
                                config.DEFAULT_PAYLOAD_SIZE_BYTES, remaining
                            )
                            if len(payload) != expected_chunk_size:
                                raise ValueError("Unexpected DATA payload size")

                            if len(payload) == remaining:
                                message = (message_data + payload).decode(config.TEXT_ENCODING)
                                print(f"{address[0]}:{address[1]} > {message}")
                                message_data.clear()
                                message_source = None
                                expected_size = None
                            else:
                                message_data.extend(payload)

                        last_ack = sequence
                        last_ack_by_client[address] = last_ack
                    else:
                        print(f"Ignored packet {sequence}, last accepted: {last_ack}")
                except ValueError as exc:
                    print(f"Discarded packet: {exc}")

                if last_ack != config.NO_ACK_NUMBER:
                    sock.sendto(encode_ack_packet(last_ack), address)
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    # print("hello world!")
    main()
