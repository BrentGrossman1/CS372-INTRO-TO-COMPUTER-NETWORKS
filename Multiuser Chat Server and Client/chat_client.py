import sys
import socket
import json
import threading

from chatui import init_windows, read_command, print_message, end_windows

receive_buffer = b''


def get_next_packet(sock):
    """
    Return the next full packet (payload only) from the socket,
    or None if the server hung up.
    """
    global receive_buffer

    while True:
        if len(receive_buffer) >= 2:
            payload_length = int.from_bytes(receive_buffer[:2], "big")
            packet_length = payload_length + 2

            if len(receive_buffer) >= packet_length:
                payload_bytes = receive_buffer[2:packet_length]
                receive_buffer = receive_buffer[packet_length:]
                return payload_bytes

        try:
            received_data = sock.recv(4096)
        except ConnectionResetError:
            return None

        if received_data == b'':
            return None

        receive_buffer += received_data


def send_packet(sock, packet):
    """
    Encode a dict as JSON, add the 2-byte length, and send it all.
    """
    json_bytes = json.dumps(packet).encode()
    length_header = len(json_bytes).to_bytes(2, "big")
    sock.sendall(length_header + json_bytes)


def receive_messages(sock):
    """
    Runs in the receiver thread: print every packet from the server.
    """
    while True:
        payload_bytes = get_next_packet(sock)

        if payload_bytes is None:
            print_message("*** disconnected from server")
            return

        packet = json.loads(payload_bytes.decode())

        if packet["type"] == "chat":
            print_message(f"{packet['nick']}: {packet['message']}")

        elif packet["type"] == "join":
            print_message(f"*** {packet['nick']} has joined the chat")

        elif packet["type"] == "leave":
            print_message(f"*** {packet['nick']} has left the chat")


def main(argv):
    try:
        nick = argv[1]
        host = argv[2]
        port = int(argv[3])
    except (IndexError, ValueError):
        print("usage: chat_client.py nick host port", file=sys.stderr)
        return 1

    client_socket = socket.socket()
    client_socket.connect((host, port))

    init_windows()

    # daemon thread so the program can exit while it's blocked in recv()
    receiver_thread = threading.Thread(target=receive_messages, args=(client_socket,), daemon=True)
    receiver_thread.start()

    # hello must be the first packet so the server knows our nick
    send_packet(client_socket, {"type": "hello", "nick": nick})

    while True:
        try:
            user_input = read_command(f"{nick}> ")
        except KeyboardInterrupt:
            break

        if user_input == "":
            continue

        if user_input.startswith("/"):
            if user_input == "/q":
                break

            print_message(f"*** unknown command: {user_input}")
            continue

        # sending fails once the server is gone, so exit cleanly instead of crashing
        try:
            send_packet(client_socket, {"type": "chat", "message": user_input})
        except OSError:
            print_message("*** can't send, server is gone")
            break

    end_windows()
    client_socket.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))