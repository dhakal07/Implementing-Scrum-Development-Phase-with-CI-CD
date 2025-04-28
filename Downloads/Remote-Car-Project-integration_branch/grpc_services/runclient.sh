#!/bin/bash
# make it executable (only once) : chmod +x run.sh
# ./run.sh
# Get absolute path of the project root
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Add grpc_commands to PYTHONPATH
export PYTHONPATH="$PROJECT_DIR"


# Run server.py
~/miniconda3/envs/Remote-Car-Project/bin/python3 "$PROJECT_DIR/grpc_services/client.py"