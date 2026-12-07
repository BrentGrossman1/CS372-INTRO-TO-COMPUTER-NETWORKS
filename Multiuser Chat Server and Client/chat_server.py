import sys
import socket
import select
import json


def get_next_packet(receive_buffer):
    """
    Pull one complete packet off the front of the buffer.
    Returns (payload_bytes, remaining_buffer), or (None, receive_buffer) if
    there isn't a full packet yet.
    """
    if len(receive_buffer) < 2:
        return None, receive_buffer

    payload_length = int.from_bytes(receive_buffer[:2], "big")

    if len(receive_buffer) < payload_length + 2:
        return None, receive_buffer

    payload_bytes = receive_buffer[2:payload_length + 2]
    remaining_buffer = receive_buffer[payload_length + 2:]
    return payload_bytes, remaining_buffer


def send_packet(sock, packet):
    """
    Encode a dict as JSON, add the 2-byte length, and send it all.
    """
    json_bytes = json.dumps(packet).encode()
    length_header = len(json_bytes).to_bytes(2, "big")
    sock.sendall(length_header + json_bytes)


def broadcast(client_nicks, packet):
    """
    Send a packet to every client that has said hello.
    """
    for client_socket in client_nicks:
        send_packet(client_socket, packet)


def run_server(port):
    listener_socket = socket.socket()
    # lets the server restart right away on the same port
    listener_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener_socket.bind(('', port))
    listener_socket.listen()

    print("waiting for connections")

    sockets_to_monitor = {listener_socket}
    receive_buffers = {}    # client socket -> bytes received so far
    client_nicks = {}       # client socket -> nickname

    while True:
        # wait until a socket is ready; 1 second timeout so Ctrl-C works on Windows
        readable_sockets, _, _ = select.select(sockets_to_monitor, [], [], 1)

        for sock in readable_sockets:
            # listener ready means a new client is connecting
            if sock == listener_socket:
                new_client_socket, client_address = listener_socket.accept()
                print(f"{client_address}: connected")
                sockets_to_monitor.add(new_client_socket)
                receive_buffers[new_client_socket] = b''
            else:
                # Windows raises ConnectionResetError if a client closes abruptly
                try:
                    received_data = sock.recv(4096)
                except ConnectionResetError:
                    received_data = b''

                # empty bytes means the client disconnected
                if received_data == b'':
                    print(f"{sock.getpeername()}: disconnected")
                    sockets_to_monitor.remove(sock)
                    del receive_buffers[sock]

                    # remove the nick before broadcasting so we don't send to the closed socket
                    if sock in client_nicks:
                        leaving_nick = client_nicks.pop(sock)
                        broadcast(client_nicks, {"type": "leave", "nick": leaving_nick})

                    sock.close()
                else:
                    receive_buffers[sock] += received_data

                    # one recv() can hold several packets, so handle all complete ones
                    while True:
                        payload_bytes, receive_buffers[sock] = get_next_packet(receive_buffers[sock])

                        if payload_bytes is None:
                            break

                        packet = json.loads(payload_bytes.decode())

                        if packet["type"] == "hello":
                            client_nicks[sock] = packet["nick"]
                            broadcast(client_nicks, {"type": "join", "nick": client_nicks[sock]})

                        elif packet["type"] == "chat":
                            broadcast(client_nicks, {
                                "type": "chat",
                                "nick": client_nicks[sock],
                                "message": packet["message"]
                            })


def main(argv):
    try:
        port = int(argv[1])
    except (IndexError, ValueError):
        print("usage: chat_server.py port", file=sys.stderr)
        return 1

    try:
        run_server(port)
    except KeyboardInterrupt:
        print("server shutting down")


if __name__ == "__main__":
    sys.exit(main(sys.argv))