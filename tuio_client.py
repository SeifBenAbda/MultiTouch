import socket
import sys
import threading
from typing import List, Dict, Any, Callable
from pythonosc import dispatcher
from pythonosc import osc_server

class TuioCursor:
    """Represents a touch point/cursor in the TUIO protocol"""
    def __init__(self, session_id, cursor_id, x, y, x_speed=0, y_speed=0):
        self.session_id = session_id
        self.cursor_id = cursor_id
        self.x = x
        self.y = y
        self.x_speed = x_speed
        self.y_speed = y_speed

    def getSessionID(self):
        return self.session_id
        
    def getCursorID(self):
        return self.cursor_id
        
    def getX(self):
        return self.x
        
    def getY(self):
        return self.y

    def getXSpeed(self):
        return self.x_speed
        
    def getYSpeed(self):
        return self.y_speed

class TuioListener:
    """Interface for classes that want to receive TUIO events"""
    def addTuioCursor(self, tcur):
        """Called when a new cursor/touch point is detected"""
        pass
        
    def updateTuioCursor(self, tcur):
        """Called when a cursor/touch point is updated"""
        pass
        
    def removeTuioCursor(self, tcur):
        """Called when a cursor/touch point is removed"""
        pass

class TuioClient:
    """Client that receives TUIO messages and dispatches them to listeners"""
    def __init__(self, port=3333):
        self.port = port
        self.listeners = []
        self.cursors = {}
        self.dispatcher = dispatcher.Dispatcher()
        self.server = None
        self.is_connected = False
        
    def addTuioListener(self, listener):
        """Add a listener to receive TUIO events"""
        if listener not in self.listeners:
            self.listeners.append(listener)
            
    def removeTuioListener(self, listener):
        """Remove a listener"""
        if listener in self.listeners:
            self.listeners.remove(listener)
            
    def _handle_add(self, addr, *args):
        """Handle /tuio/2Dcur/add messages"""
        session_id = args[0]
        cursor_id = args[1]
        x, y = args[2], args[3]
        cursor = TuioCursor(session_id, cursor_id, x, y)
        self.cursors[session_id] = cursor
        for listener in self.listeners:
            listener.addTuioCursor(cursor)
            
    def _handle_update(self, addr, *args):
        """Handle /tuio/2Dcur/set messages"""
        session_id = args[0]
        if session_id in self.cursors:
            cursor = self.cursors[session_id]
            cursor.x, cursor.y = args[2], args[3]
            if len(args) > 4:
                cursor.x_speed, cursor.y_speed = args[4], args[5]
            for listener in self.listeners:
                listener.updateTuioCursor(cursor)
                
    def _handle_remove(self, addr, *args):
        """Handle /tuio/2Dcur/fseq messages with removal information"""
        session_id = args[0]
        if session_id in self.cursors:
            cursor = self.cursors[session_id]
            for listener in self.listeners:
                listener.removeTuioCursor(cursor)
            del self.cursors[session_id]
            
    def _handle_alive(self, addr, *args):
        """Handle /tuio/2Dcur/alive messages"""
        alive_cursors = set(args)
        current_cursors = set(self.cursors.keys())
        
        # Remove cursors that are no longer alive
        for session_id in current_cursors - alive_cursors:
            if session_id in self.cursors:
                cursor = self.cursors[session_id]
                for listener in self.listeners:
                    listener.removeTuioCursor(cursor)
                del self.cursors[session_id]
                
    def connect(self, start_server=True):
        """Connect to TUIO source and start listening for messages"""
        self.dispatcher.map("/tuio/2Dcur/add", self._handle_add)
        self.dispatcher.map("/tuio/2Dcur/set", self._handle_update)
        self.dispatcher.map("/tuio/2Dcur/alive", self._handle_alive)
        self.dispatcher.map("/tuio/2Dcur/fseq", lambda *args: None)  # Just acknowledge
        
        try:
            self.server = osc_server.ThreadingOSCUDPServer(
                ("127.0.0.1", self.port), self.dispatcher)
            print(f"TUIO client listening on port {self.port}")
            self.is_connected = True
            
            if start_server:
                self.server.serve_forever()
            return True
        except Exception as e:
            print(f"Error connecting to TUIO server: {e}")
            return False

    def disconnect(self):
        """Disconnect from TUIO source"""
        if self.server and self.is_connected:
            self.server.shutdown()
            self.is_connected = False
            print("Disconnected from TUIO server")
