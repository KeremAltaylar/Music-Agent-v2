from pythonosc import udp_client

class OscClient:
    def __init__(self, ip: str = "127.0.0.1", port: int = 9000):
        self.ip = ip
        self.port = port
        self.client = udp_client.SimpleUDPClient(ip, port)

    def update_connection(self, ip: str, port: int):
        self.ip = ip
        self.port = port
        self.client = udp_client.SimpleUDPClient(ip, port)
        print(f"OSC Destination Updated: {ip}:{port}")

    def send_message(self, address: str, value):
        try:
            self.client.send_message(address, value)
            # print(f"[OSC] Sent {address}: {value}") # Comment out to reduce spam
        except Exception as e:
            print(f"OSC Error: {e}")
