#!/bin/bash
# Only for a newly created companion. Ordinary chats use peer-chat-spawn.sh.
exec python3 -B "${BASH_SOURCE[0]%/*}/peer_pair.py" "$@"
