# Example usage:
#
# python select_server.py 3490

import sys
import socket
import select

def run_server(port):
    # TODO--fill this in
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(('', port))
    listener.listen()

    print(f"waiting for connections")

    # Create a list of sockets to monitor for incoming data
    sockets_to_monitor = [listener]

    try:
        while True:
            # Use select to wait for any of the sockets to be ready for reading
            readable_sockets, _, _ = select.select(sockets_to_monitor, [], [], 1)

            for sock in readable_sockets:
                if sock is listener:
                    # Accept a new connection
                    client_socket, client_address = listener.accept()
                    print(f"{client_address}: connected")
                    sockets_to_monitor.append(client_socket)
                else:
                    # Receive data from an existing client socket
                    data = sock.recv(1024)
                    if data:
                        print(f"{sock.getpeername()} {len(data)} bytes: {data}")
                    else:
                        # Client has closed the connection
                        print(f"{sock.getpeername()}: disconnected")
                        sockets_to_monitor.remove(sock)
                        sock.close()
    except KeyboardInterrupt:
        print("Server shutting down")

#--------------------------------#
# Do not modify below this line! #
#--------------------------------#

def usage():
    print("usage: select_server.py port", file=sys.stderr)

def main(argv):
    try:
        port = int(argv[1])
    except:
        usage()
        return 1

    run_server(port)

if __name__ == "__main__":
    sys.exit(main(sys.argv))
