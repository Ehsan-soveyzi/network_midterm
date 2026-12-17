import argparse
import socket
import config 
from protocol import encode_data_packet,decode_ack_packet

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-ip",required=True)
    parser.add_argument("--server-port",type=int,required=True)
    args = parser.parse_args()
    server = (args.server_ip,args.server_port)
    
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
            sock.sendto(packet,server)
            while True:
                reply, server_address = sock.recvfrom(config.RECEIVE_BUFFER_SIZE_BYTES)
                try:
                    ack = decode_ack_packet(reply)
                except ValueError:
                    continue
                if ack == sequence:
                    break
            print(f"ACK {sequence} received.")
            sequence += 1
            # print(f"Send {len(data)} bytes")
            
if __name__ == "__main__":
    main()
    

    