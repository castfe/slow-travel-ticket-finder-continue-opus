# Use the official Microsoft Python devcontainer image as base
FROM mcr.microsoft.com/devcontainers/python:3.11

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies that might be needed
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends \
    curl \
    wget \
    git \
    vim \
    less \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create workspace directory
WORKDIR /workspaces/flight-finder

# Pre-install common Python development tools
RUN pip install --upgrade pip setuptools wheel

# Note: Project dependencies will be installed via postCreateCommand
# This keeps the image lighter and allows for easier updates
