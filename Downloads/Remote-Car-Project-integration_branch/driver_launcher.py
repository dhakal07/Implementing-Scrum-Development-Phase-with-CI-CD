from grpc_services.client import start_grpc_client
from control.udp.control_sender import start_udp_sender
import threading

def main():
    threads = [
        threading.Thread(target=start_udp_sender, daemon=True),
        threading.Thread(target=start_grpc_client, daemon=True)

    ]

    for t in threads:
        t.start()

    try:
        # Keep main thread alive to catch Ctrl+C
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("Shutting down system...")

if __name__ == '__main__':
    main()


