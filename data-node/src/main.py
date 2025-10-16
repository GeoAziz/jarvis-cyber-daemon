import time
import os

NODE_ROLE = os.getenv("NODE_ROLE", "unknown")
print(f"🚀 {NODE_ROLE} node starting...")

while True:
    print(f"💓 {NODE_ROLE} heartbeat")
    time.sleep(10)
