#!/bin/bash
#
# AWS ECS Container Management Tool - Setup and Run Script
# This script handles everything: creates venv, installs dependencies, and runs the tool
#

set -e  # Exit on error

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}AWS ECS Container Management Tool${NC}"
echo -e "${GREEN}====================================${NC}\n"

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python 3 is not installed${NC}"
    echo "Please install Python 3.7 or higher"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    python3 -m venv .venv
    echo -e "${GREEN}✓ Virtual environment created${NC}\n"
fi

# Activate virtual environment
echo -e "${YELLOW}Activating virtual environment...${NC}"
source .venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}\n"

# Install/upgrade dependencies
echo -e "${YELLOW}Installing dependencies from requirements.txt...${NC}"
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo -e "${GREEN}✓ Dependencies installed${NC}\n"

# Run the main Python application
echo -e "${GREEN}Starting AWS ECS Container Management Tool...${NC}"
echo -e "${GREEN}====================================${NC}\n"
python main.py

# Deactivate virtual environment on exit
deactivate
