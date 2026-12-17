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
        
        try:
            while True:
                data , address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                try:
                    sequence, payload = decode_data_packet(data)
                    message = payload.decode(config.TEXT_ENCODING)
                except ValueError as exc:
                    print(f"Discarded packet: {exc}")
                    continue
                print(f"{address[0]}:{address[1]} > {message}")
                ack_packet = encode_ack_packet(sequence)
                sock.sendto(ack_packet, address)
        except KeyboardInterrupt:
            print("\nServer stopped.")
            

if __name__ == "__main__":
    # print("hello world!")
    main()
    