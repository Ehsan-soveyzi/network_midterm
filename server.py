import argparse
import socket
import config
from protocol import decode_data_packet, encode_ack_packet

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    args = parser.parse_args()
    
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((config.LOOPBACK_IP,args.port))
        print(f"Listening on {config.LOOPBACK_IP}:{args.port}")
        last_ack_by_client = {}
        drop_first_ack = True
        try:
            while True:
                data , address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                last_ack = last_ack_by_client.get(address,config.NO_ACK_NUMBER)
                try:
                    sequence, payload = decode_data_packet(data)
                    if sequence == last_ack + 1:
                        message = payload.decode(config.TEXT_ENCODING)
                        print(f"{address[0]}:{address[1]} > {message}")
                        last_ack = sequence
                        last_ack_by_client[address] = last_ack
                    else:
                        print(f"Ignore DATA {sequence}, last accepted: {last_ack}")
                except ValueError as exc:
                    print(f"Discarded packet: {exc}")
                    continue
                
                if last_ack != config.NO_ACK_NUMBER:
                    # if drop_first_ack:
                    #     drop_first_ack = False
                    #     print("Test: dropped first ACK")
                    #     continue
                    sock.sendto(encode_ack_packet(last_ack), address)
        except KeyboardInterrupt:
            print("\nServer stopped.")
            

if __name__ == "__main__":
    # print("hello world!")
    main()
    