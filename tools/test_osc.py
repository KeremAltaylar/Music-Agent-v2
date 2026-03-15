import argparse
import time
from pythonosc import udp_client

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", default="127.0.0.1", help="The ip of the OSC server")
    parser.add_argument("--port", type=int, default=9000, help="The port the OSC server is listening on")
    args = parser.parse_args()

    client = udp_client.SimpleUDPClient(args.ip, args.port)

    print(f"Sending OSC messages to {args.ip}:{args.port}...")
    print("Check your PROTOKOL/OSC Monitor now!")
    print("Press Ctrl+C to stop.")

    try:
        count = 0
        while True:
            client.send_message("/test/osc", count)
            client.send_message("/test/ping", "hello")
            print(f"Sent /test/osc: {count}")
            count += 1
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTest stopped.")

if __name__ == "__main__":
    main()