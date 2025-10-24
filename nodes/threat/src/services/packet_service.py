import scapy.all as scapy
from scapy.layers import http
import pyshark
import threading
from datetime import datetime
import os
from loguru import logger

from config import INTERFACE, PCAP_DIR

class PacketService:
    def __init__(self, analysis_service):
        self.analysis_service = analysis_service
        self.capture_active = False
        self.capture_thread = None
        
        # Ensure PCAP directory exists
        os.makedirs(PCAP_DIR, exist_ok=True)
    
    def start_capture(self):
        """Start packet capture"""
        if self.capture_active:
            logger.warning("Packet capture already running")
            return
        
        self.capture_active = True
        self.capture_thread = threading.Thread(target=self._capture_packets)
        self.capture_thread.daemon = True
        self.capture_thread.start()
        logger.info("Started packet capture")
    
    def stop_capture(self):
        """Stop packet capture"""
        if not self.capture_active:
            logger.warning("Packet capture not running")
            return
        
        self.capture_active = False
        if self.capture_thread:
            self.capture_thread.join()
        logger.info("Stopped packet capture")
    
    def _capture_packets(self):
        """Capture packets using Scapy"""
        current_pcap = os.path.join(PCAP_DIR, f"capture_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pcap")
        
        def packet_callback(packet):
            if not self.capture_active:
                return
            
            # Write packet to PCAP file
            scapy.wrpcap(current_pcap, packet, append=True)
            
            # Process packet for analysis
            if packet.haslayer(http.HTTPRequest):
                self.analysis_service.analyze_http_packet(packet)
        
        try:
            scapy.sniff(
                iface=INTERFACE,
                prn=packet_callback,
                store=False,
                stop_filter=lambda _: not self.capture_active
            )
        except Exception as e:
            logger.error(f"Packet capture error: {str(e)}")
            self.capture_active = False