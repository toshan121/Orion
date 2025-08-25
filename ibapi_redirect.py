#!/usr/bin/env python3
"""
IBAPI MINIMAL REDIRECT PATCH
Surgically redirects ibapi connection to our simulated gateway
WITHOUT breaking any existing functionality
Your algos remain COMPLETELY unchanged!
"""

import socket
import sys
import os
from typing import Optional

# Store original socket.socket before patching
_original_socket = socket.socket


class RedirectSocket(socket.socket):
    """
    Custom socket that redirects IB connections to our simulator
    Everything else passes through normally
    """
    
    def __init__(self, family=-1, type=-1, proto=-1, fileno=None):
        super().__init__(family, type, proto, fileno)
        self._is_ib_connection = False
        self._redirect_enabled = os.getenv('IB_REDIRECT', 'FALSE').upper() == 'TRUE'
    
    def connect(self, address):
        """
        Intercept connect() calls and redirect IB connections
        """
        # Handle both tuple addresses (host, port) and Unix socket paths
        if isinstance(address, tuple) and len(address) == 2:
            host, port = address
            
            # Check if this is an IB connection (ports 7496, 7497, 4001, 4002)
            ib_ports = [7496, 7497, 4001, 4002]
            
            if self._redirect_enabled and port in ib_ports:
                # Redirect to our simulated gateway
                redirect_port = int(os.getenv('IB_SIM_PORT', '4001'))
                print(f"🔄 REDIRECTING IB connection from {host}:{port} to 127.0.0.1:{redirect_port}")
                self._is_ib_connection = True
                # Connect to our simulator instead
                super().connect(('127.0.0.1', redirect_port))
            else:
                # Normal connection for everything else
                super().connect(address)
        else:
            # Unix socket or other address format - pass through unchanged
            super().connect(address)


def enable_redirect():
    """
    Enable the IB connection redirect
    Call this BEFORE importing ibapi in your algo
    """
    print("✅ IB Redirect ENABLED - connections will go to simulator")
    print("   Your algo code remains COMPLETELY UNCHANGED")
    
    # Patch socket.socket
    socket.socket = RedirectSocket
    
    # Also patch the socket module in ibapi if already imported
    if 'ibapi' in sys.modules:
        # If ibapi is already imported, we need to patch its socket reference
        import ibapi.connection
        ibapi.connection.socket.socket = RedirectSocket
        print("   Patched existing ibapi import")


def disable_redirect():
    """
    Disable the redirect and restore normal IB connections
    """
    print("🔄 IB Redirect DISABLED - connections will go to real IB")
    
    # Restore original socket
    socket.socket = _original_socket
    
    # Restore in ibapi if imported
    if 'ibapi' in sys.modules:
        import ibapi.connection
        ibapi.connection.socket.socket = _original_socket


def is_redirect_enabled() -> bool:
    """Check if redirect is currently enabled"""
    return socket.socket == RedirectSocket


# AUTOMATIC ENABLE based on environment variable
if os.getenv('IB_REDIRECT', 'FALSE').upper() == 'TRUE':
    enable_redirect()