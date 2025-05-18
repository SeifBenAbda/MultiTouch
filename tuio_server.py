from pythonosc import udp_client
from pythonosc import osc_bundle_builder
from pythonosc import osc_message_builder
import time

class TuioServer:
    def __init__(self, ip="127.0.0.1", port=3333):
        """Initialize TUIO server with target IP and port"""
        self.client = udp_client.SimpleUDPClient(ip, port)
        self.frame_seq = 0
        self.session_id = int(time.time()) % 1000  # Simple session ID
        self.screen_width = 0
        self.screen_height = 0
        
    def set_dimensions(self, width, height):
        """Set screen dimensions for coordinate normalization"""
        self.screen_width = width
        self.screen_height = height
    
    def normalize_position(self, x, y):
        """Convert pixel coordinates to normalized [0.0-1.0] range"""
        if self.screen_width == 0 or self.screen_height == 0:
            return 0.5, 0.5  # Default if dimensions not set
        
        norm_x = max(0.0, min(1.0, x / self.screen_width))
        norm_y = max(0.0, min(1.0, y / self.screen_height))
        return norm_x, norm_y
    
    def send_tuio_data(self, blobs):
        """Send TUIO messages for all tracked blobs"""
        # Create bundle builder
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        
        # Add source message
        source_msg = osc_message_builder.OscMessageBuilder(address="/tuio/2Dcur")
        source_msg.add_arg("source")
        source_msg.add_arg("multitouch_tracker")
        bundle.add_content(source_msg.build())
        
        # Add alive message with active cursor IDs
        alive_msg = osc_message_builder.OscMessageBuilder(address="/tuio/2Dcur")
        alive_msg.add_arg("alive")
        for blob in blobs:
            alive_msg.add_arg(blob['id'])
        bundle.add_content(alive_msg.build())
        
        # Add set messages for each cursor
        for blob in blobs:
            set_msg = osc_message_builder.OscMessageBuilder(address="/tuio/2Dcur")
            set_msg.add_arg("set")
            set_msg.add_arg(blob['id'])  # Session ID
            
            # Normalize position
            norm_x, norm_y = self.normalize_position(blob['center'][0], blob['center'][1])
            
            set_msg.add_arg(norm_x)  # X position (normalized)
            set_msg.add_arg(norm_y)  # Y position (normalized)
            set_msg.add_arg(0.0)     # X velocity
            set_msg.add_arg(0.0)     # Y velocity
            set_msg.add_arg(0.0)     # Acceleration
            
            bundle.add_content(set_msg.build())
        
        # Add fseq message
        fseq_msg = osc_message_builder.OscMessageBuilder(address="/tuio/2Dcur")
        fseq_msg.add_arg("fseq")
        fseq_msg.add_arg(self.frame_seq)
        bundle.add_content(fseq_msg.build())
        
        # Increment frame sequence number
        self.frame_seq += 1
        
        # Send the bundle
        self.client.send(bundle.build())