# Flight Finder Devcontainer

This devcontainer provides a complete development environment for the Flight Finder project.

## Features

- **Python 3.11** - The recommended Python version for this project
- **Pre-configured VS Code** - With Python extensions, linting, and formatting
- **Testing Support** - pytest configured and ready to run
- **Code Formatting** - Black and isort for consistent code style
- **Linting** - Ruff for fast Python linting
- **Persistent Data** - Data, logs, and checkpoints directories are mounted for persistence

## What's Included

### VS Code Extensions
- Python (ms-python.python)
- Pylance for enhanced IntelliSense
- Black formatter
- isort for import organization
- Ruff linter
- Jupyter for notebook support

### Python Tools
- pytest - Testing framework
- black - Code formatter
- isort - Import sorter
- ruff - Fast Python linter
- fast-flights - Flight search library (from requirements.txt)

### Pre-configured Settings
- Auto-formatting on save
- Import organization on save
- pytest test discovery
- Python 3.11 interpreter
- Tab size: 4 spaces

## Getting Started

### Prerequisites
- Docker installed on your system
- VS Code with the "Dev Containers" extension

### Opening the Project

1. Open this project in VS Code
2. When prompted, click "Reopen in Container" (or use Command Palette: "Dev Containers: Reopen in Container")
3. Wait for the container to build and start (first time takes ~2-5 minutes)
4. The container will automatically install all dependencies

### Running the Application

Once the container is running, open a terminal in VS Code and run:

```bash
cd flight_finder
python main.py
```

Or with command-line arguments:

```bash
cd flight_finder
python main.py --from SFO --to LIS --depart 2025-06-01 --return 2025-06-10 --budget 2000
```

### Running Tests

```bash
cd flight_finder
pytest tests/ -v
```

Or use VS Code's built-in test explorer (flask icon in the sidebar).

### Code Formatting

Formatting happens automatically on save, or manually:

```bash
# Format a specific file
black flight_finder/main.py

# Format all Python files
black flight_finder/

# Sort imports
isort flight_finder/
```

### Linting

```bash
# Lint the project
ruff check flight_finder/

# Auto-fix issues
ruff check --fix flight_finder/
```

## Persistent Data

The following directories are mounted and persist between container rebuilds:
- `flight_finder/data/` - Airport database and flight cache
- `flight_finder/logs/` - Search logs
- `flight_finder/checkpoints/` - Resume checkpoints

## Troubleshooting

### Container won't start
- Make sure Docker is running
- Try rebuilding the container: Command Palette → "Dev Containers: Rebuild Container"

### Dependencies not installed
- The `postCreateCommand` should install them automatically
- If not, manually run: `cd flight_finder && pip install -r requirements.txt`

### Python interpreter not found
- VS Code should auto-detect `/usr/local/bin/python`
- If not, use Command Palette → "Python: Select Interpreter" and choose Python 3.11

## Customization

### Adding Python Packages

1. Add the package to `flight_finder/requirements.txt`
2. Rebuild the container or manually run: `pip install -r requirements.txt`

### Adding VS Code Extensions

Edit `.devcontainer/devcontainer.json` and add to the `extensions` array:

```json
"customizations": {
  "vscode": {
    "extensions": [
      "your-publisher.your-extension"
    ]
  }
}
```

Then rebuild the container.

## Architecture

This devcontainer uses:
- **Base Image**: `mcr.microsoft.com/devcontainers/python:3.11`
- **User**: `vscode` (non-root)
- **Python Version**: 3.11
- **Package Manager**: pip

The configuration is split into:
- `devcontainer.json` - Main configuration and VS Code settings
- `Dockerfile` - Custom image definition (optional, using pre-built image by default)
