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
        self.prev_positions = {}  # To track previous positions for velocity calculation
        print(f"TUIO server initialized with target {ip}:{port}")

    def set_dimensions(self, width, height):
        """Set screen dimensions for coordinate normalization"""
        self.screen_width = width
        self.screen_height = height
        print(f"Screen dimensions set to {width}x{height}")

    def normalize_position(self, x, y):
        """Convert pixel coordinates to normalized [0.0-1.0] range"""
        if self.screen_width == 0 or self.screen_height == 0:
            return 0.5, 0.5  # Default if dimensions not set

        norm_x = max(0.0, min(1.0, x / self.screen_width))
        # TUIO uses inverted Y axis (0 at bottom, 1 at top)
        norm_y = max(0.0, min(1.0, 1.0 - (y / self.screen_height)))
        return norm_x, norm_y

    def calculate_velocity(self, blob_id, current_x, current_y):
        """Calculate velocity based on previous position"""
        if blob_id in self.prev_positions:
            prev_x, prev_y = self.prev_positions[blob_id]
            x_vel = current_x - prev_x
            y_vel = current_y - prev_y
            self.prev_positions[blob_id] = (current_x, current_y)
            return x_vel, y_vel
        else:
            self.prev_positions[blob_id] = (current_x, current_y)
            return 0.0, 0.0

    def send_tuio_data(self, blobs):
        """Send TUIO messages for all tracked blobs"""
        print(f"Sending TUIO data for {len(blobs)} blobs")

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

            # Calculate velocity
            x_vel, y_vel = self.calculate_velocity(blob['id'], norm_x, norm_y)

            set_msg.add_arg(norm_x)  # X position (normalized)
            set_msg.add_arg(norm_y)  # Y position (normalized)
            set_msg.add_arg(x_vel)   # X velocity
            set_msg.add_arg(y_vel)   # Y velocity
            set_msg.add_arg(0.0)     # Acceleration

            bundle.add_content(set_msg.build())
            print(f"Blob {blob['id']}: pos=({norm_x:.3f},{norm_y:.3f}), vel=({x_vel:.3f},{y_vel:.3f})")

        # Add fseq message
        fseq_msg = osc_message_builder.OscMessageBuilder(address="/tuio/2Dcur")
        fseq_msg.add_arg("fseq")
        fseq_msg.add_arg(self.frame_seq)
        bundle.add_content(fseq_msg.build())

        # Increment frame sequence number
        self.frame_seq += 1

        # Send the bundle
        try:
            self.client.send(bundle.build())
            if len(blobs) > 0:
                print(f"TUIO bundle sent successfully (frame {self.frame_seq-1})")
        except Exception as e:
            print(f"Error sending TUIO bundle: {e}")

        # Clean up old blob positions that are no longer active
        current_ids = {blob['id'] for blob in blobs}
        for blob_id in list(self.prev_positions.keys()):
            if blob_id not in current_ids:
                del self.prev_positions[blob_id]