from zk import ZK

try:
    zk = ZK(
        "192.168.1.101",
        port=4370,
        timeout=20,
        password=1,
        force_udp=True,
        ommit_ping=True
    )

    print("Connecting...")

    conn = zk.connect()

    print("CONNECTED SUCCESSFULLY!")

    print(conn.get_device_name())

    conn.disconnect()

except Exception as e:
    print("ERROR:")
    print(e)