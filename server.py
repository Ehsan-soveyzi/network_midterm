import argparse
import socket
import config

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
                message = data.decode(config.TEXT_ENCODING)
                print(f"{address[0]}:{address[1]} > {message}")
        except KeyboardInterrupt:
            print("\nServer stopped.")
            

if __name__ == "__main__":
    # print("hello world!")
    main()
    