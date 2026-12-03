#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP stdio 入口：python3 mimir_multiview_mcp.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mimir_multiview import build_server

if __name__ == "__main__":
    build_server().run()
