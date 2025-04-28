from grpc_services.server import start_grpc_server
from control.udp.control_receiver import start_udp_receiver
import threading

def main():
    threads = [
        threading.Thread(target=start_udp_receiver, daemon=True),
        threading.Thread(target=start_grpc_server, daemon=True)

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



