FROM python:3.11-slim

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:0.4 /uv /bin/uv

WORKDIR /app

# Copy dependency definition
COPY pyproject.toml .
COPY README.md .

# Create dummy src so editable install works if needed, or simply install dependencies
COPY . .

# Generate the virtual environment and install app
RUN uv venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN uv pip install -e .

# Expose any required ports (if integrating with OpenEnv API directly later)
EXPOSE 8000

# Set entrypoint to our baseline or env wrapper
CMD ["python", "baseline.py"]
