#!/usr/bin/env python3
"""
Protocol-Accurate Modbus/TCP Proof-of-Concept Demonstration (Cause #9)
Implements 7-byte MBAP header + PDU function codes 0x01 (Read Coils) and
0x05 (Write Single Coil) using ONLY the Python 3 standard library.

Runs entirely on local loopback (127.0.0.1) in two modes:
  1. Unmitigated native Modbus/TCP (no authentication field)
  2. Mitigated application-layer pre-shared-token preamble wrapper
"""

import socket
import struct
import threading
import time

PRE_SHARED_TOKEN = b"DT-ICPS-DEMO-TOKEN-2026\n"


class ModbusTCPServer:
    def __init__(self, require_token=False):
        self.require_token = require_token
        self.coils = [False] * 8
        self.logs = []
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self.port = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._running = True
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _log(self, msg):
        self.logs.append(msg)

    def _serve(self):
        self._sock.settimeout(0.5)
        while self._running:
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.settimeout(2.0)
                if self.require_token:
                    preamble = conn.recv(len(PRE_SHARED_TOKEN))
                    if preamble != PRE_SHARED_TOKEN:
                        self._log("SERVER: Rejected unauthenticated client (missing/invalid token preamble). Connection closed.")
                        continue
                    self._log("SERVER: Client authenticated via valid pre-shared token preamble.")
                while True:
                    hdr = conn.recv(7)
                    if len(hdr) < 7:
                        break
                    tx_id, proto_id, length, unit_id = struct.unpack(">HHHB", hdr)
                    pdu = conn.recv(length - 1)
                    if not pdu:
                        break
                    fc = pdu[0]
                    if fc == 0x01:  # Read Coils
                        addr, qty = struct.unpack(">HH", pdu[1:5])
                        val = 1 if self.coils[addr] else 0
                        resp_pdu = struct.pack(">BBB", 0x01, 1, val)
                        self._log(f"SERVER: Executed 0x01 Read Coils addr={addr} -> COIL[{addr}]={self.coils[addr]}")
                    elif fc == 0x05:  # Write Single Coil
                        addr, raw_val = struct.unpack(">HH", pdu[1:5])
                        self.coils[addr] = (raw_val == 0xFF00)
                        resp_pdu = pdu[:5]
                        self._log(f"SERVER: Executed 0x05 Write Single Coil addr={addr} -> COIL[{addr}]={self.coils[addr]}")
                    else:
                        resp_pdu = struct.pack(">BB", fc | 0x80, 0x01)
                    resp_hdr = struct.pack(">HHHB", tx_id, proto_id, len(resp_pdu) + 1, unit_id)
                    conn.sendall(resp_hdr + resp_pdu)

    def stop(self):
        self._running = False
        self._sock.close()


def build_frame(tx_id, fc, addr, val_or_qty):
    pdu = struct.pack(">BHH", fc, addr, val_or_qty)
    mbap = struct.pack(">HHHB", tx_id, 0x0000, len(pdu) + 1, 1)
    return mbap + pdu


def run_demo():
    # --- Scenario 1: Unmitigated ---
    srv1 = ModbusTCPServer(require_token=False)
    unmit_log = ["=== UNMITIGATED MODBUS/TCP RUN (Cause #9) ===",
                 "SERVER: Native Modbus/TCP has no authentication field. Any reachable client may issue commands."]
    with socket.create_connection(("127.0.0.1", srv1.port), timeout=2.0) as s:
        unmit_log.append("ATTACKER: Connected over raw TCP with no credentials or handshake.")
        s.sendall(build_frame(1, 0x01, 0, 1))
        resp = s.recv(64)
        coil_val = bool(resp[9] & 1)
        unmit_log.append(f"ATTACKER: 0x01 Read Coils -> COIL[0] = {coil_val} (reconnaissance succeeded, zero auth)")
        s.sendall(build_frame(2, 0x05, 0, 0xFF00))
        _ = s.recv(64)
        unmit_log.append(f"ATTACKER: 0x05 Write Single Coil(0, True) -> ACCEPTED! Final COIL[0] = {srv1.coils[0]}")
    time.sleep(0.1)
    unmit_log.extend(srv1.logs)
    srv1.stop()

    # --- Scenario 2: Mitigated ---
    srv2 = ModbusTCPServer(require_token=True)
    mit_log = ["=== MITIGATED MODBUS/TCP RUN (Pre-Shared Token Preamble Wrapper) ==="]
    with socket.create_connection(("127.0.0.1", srv2.port), timeout=2.0) as s:
        mit_log.append("ATTACKER: Connected without token preamble and sent raw 0x05 Write Single Coil...")
        s.sendall(build_frame(1, 0x05, 0, 0xFF00))
        resp = s.recv(64)
        mit_log.append(f"ATTACKER: Server closed connection (bytes received={len(resp)}). COIL[0] remains {srv2.coils[0]}.")
    with socket.create_connection(("127.0.0.1", srv2.port), timeout=2.0) as s:
        mit_log.append("CONTROL_CLIENT: Supplying valid pre-shared token preamble + 0x05 Write Single Coil(0, True)...")
        s.sendall(PRE_SHARED_TOKEN + build_frame(2, 0x05, 0, 0xFF00))
        resp = s.recv(64)
        mit_log.append(f"CONTROL_CLIENT: Authenticated write succeeded (bytes={len(resp)}). Final COIL[0] = {srv2.coils[0]}.")
    time.sleep(0.1)
    mit_log.extend(srv2.logs)
    srv2.stop()

    print("\n".join(unmit_log))
    print()
    print("\n".join(mit_log))
    return "\n".join(unmit_log), "\n".join(mit_log)


if __name__ == "__main__":
    u_log, m_log = run_demo()
    here = __file__
    import os
    d = os.path.dirname(os.path.abspath(here))
    with open(os.path.join(d, "poc_unmitigated_log.txt"), "w", encoding="utf-8") as f:
        f.write(u_log + "\n")
    with open(os.path.join(d, "poc_mitigated_log.txt"), "w", encoding="utf-8") as f:
        f.write(m_log + "\n")
