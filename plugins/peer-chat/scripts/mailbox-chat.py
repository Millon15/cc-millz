#!/usr/bin/env python3
"""Entry point for the installed mailbox recipe and the plugin's hooks."""
import sys

sys.dont_write_bytecode = True
from peer_mail import main

if __name__ == "__main__":
    sys.exit(main())
