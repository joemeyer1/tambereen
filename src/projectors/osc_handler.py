#!/usr/bin/env python3
# Copyright (c) 2024-2026 Joseph Meyer. MIT License.

import time
import threading

from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
from pythonosc.udp_client import SimpleUDPClient

OSC_IP = "127.0.0.1"
OSC_SEND_PORT = 7004
OSC_RECEIVE_PORT = 7005
OSC_ACK_ADDRESS = "/ack"

OSC_MOCAP_PORT = 9000


class OscHandler:
    def __init__(self):
        self.osc = SimpleUDPClient(OSC_IP, OSC_SEND_PORT)
        self.address = "/emb"

    def send_on_signal_and_wait(self, timeout: float = 5.0) -> None:
        acknowledgement_received = threading.Event()
        dispatcher = Dispatcher()
        dispatcher.map(OSC_ACK_ADDRESS, lambda address, *args: acknowledgement_received.set())

        with ThreadingOSCUDPServer((OSC_IP, OSC_RECEIVE_PORT), dispatcher) as server:
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            try:
                is_ack_received = False
                for attempt in range(8):
                    self.osc.send_message("/on", 1)
                    if acknowledgement_received.wait(timeout):
                        is_ack_received = True
                        break
                if not is_ack_received:
                    print("\nNo OSC response received. Max interface will need to be turned on manually.\n")
            finally:
                server.shutdown()
                server_thread.join()

    def print_message(self, address, *args):
        """Print every incoming OSC message."""
        timestamp = time.strftime("%H:%M:%S")
        types = [type(a).__name__ for a in args]
        print(f"[{timestamp}] Address: {address}")
        print(f"           Args:    {list(args)}")
        print(f"           Types:   {types}")
        print()
        if 'obj1' in address:
            return list(map(float, address.split(' ')))

    def start_osc_server(self):
        dispatcher = Dispatcher()
        # Print every message, regardless of address
        dispatcher.set_default_handler(self.print_message)
        server = ThreadingOSCUDPServer((OSC_IP, OSC_MOCAP_PORT), dispatcher)
        print(f"Listening for OSC on {OSC_IP}:{OSC_MOCAP_PORT}\n")
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        return server, server_thread

    def get_keypoints_from_mocap(self):
        server, server_thread = self.start_osc_server()
        try:
            server_thread.join()
        except KeyboardInterrupt:
            print("\nShutting down OSC server...")
            server.shutdown()
            server.server_close()
            
    def get_keypoints_from_mocap(self, timeout: float = 1.) -> Tensor:
        response_received = threading.Event()
        received_args: list[object] = []
        dispatcher = Dispatcher()

        def receive_audio_embeddings(address: str, *args: object) -> None:
            received_args.extend(args)
            response_received.set()

        dispatcher.map(OSC_EMB_ADDRESS, receive_audio_embeddings)

        with ThreadingOSCUDPServer((OSC_IP, OSC_RECEIVE_PORT), dispatcher) as server:
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            try:
                if not response_received.wait(timeout):
                    print("\nNo OSC response received. Max interface will need to be turned on manually.\n")
                    raise TimeoutError(f"No OSC response received at {OSC_EMB_ADDRESS} within {timeout} seconds.")

                if not received_args or not isinstance(received_args[0], float):
                    print(f"received_args: {received_args}")
                    print(f"len(received_args): {len(received_args)}")
                    print(f"type(received_args): {type(received_args)}")
                    print(f"type(received_args[0]): {type(received_args[0])}")
                    raise ValueError(f"OSC message at {OSC_EMB_ADDRESS} must contain a space-separated string.")

                values = tensor(received_args)
                if values == None:
                    raise ValueError(f"OSC message at {OSC_EMB_ADDRESS} contained an empty string.")

                return values
            finally:
                server.shutdown()
                server_thread.join()
