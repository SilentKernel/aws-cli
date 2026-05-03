# AWS ECS Container Management Tool

A simple command-line tool to access and monitor your ECS containers.

## What Does This Do?

This tool helps you:
- 🔍 Browse your ECS clusters, services, and containers
- 💻 Open a shell inside running containers
- 📋 View container logs from CloudWatch
- 🔄 Monitor logs in real-time

## Quick Start

### 1. Install Prerequisites

**Ubuntu / WSL:**
```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip awscli -y
```

**macOS:**
```bash
brew install python3 awscli
```

### 2. Configure AWS Access

```bash
aws configure
```

Enter your AWS credentials when prompted.

### 3. Run the Tool

```bash
./run.sh
```

That's it! The script automatically handles:
- Creating the Python virtual environment
- Installing all dependencies
- Running the tool

## How to Use

### Main Workflow

1. **Select a Cluster** - Choose which ECS cluster to access
2. **Select a Service** - Choose which service to manage
3. **Select a Task** - Choose a running task
4. **Select a Container** - Choose which container to access
5. **Choose an Action**:
   - **Open Shell** → Opens an interactive terminal inside the container
   - **View Logs** → Shows CloudWatch logs for the container

### Viewing Logs

When you select "View Logs", you can:

- **View recent logs** - See logs from the last 1, 6, or 24 hours
- **Tail logs** - Watch logs update in real-time (press Ctrl+C to stop)
- **Filter logs** - Search for specific keywords or patterns

### Navigation

- Enter a number to select an option
- Enter `0` to go back to the previous menu
- Press `Ctrl+C` to exit at any time

## Running the Tool

Just run:
```bash
./run.sh
```