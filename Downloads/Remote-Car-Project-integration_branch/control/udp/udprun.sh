#!/bin/bash
# make it executable (only once) : chmod +x udprun.sh
# ./run.sh
# Get absolute path of the project root
PROJECT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"

# Add grpc_commands to PYTHONPATH
export PYTHONPATH="$PROJECT_DIR"


# Run server.py
python3 "$PROJECT_DIR/control/udp/control_receiver.py"