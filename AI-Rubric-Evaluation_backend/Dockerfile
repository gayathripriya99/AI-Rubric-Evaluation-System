# Use Python 3.11 on a lightweight Linux base.
FROM python:3.11-slim

# Prevent Python from writing unnecessary bytecode files.
ENV PYTHONDONTWRITEBYTECODE=1

# Send application logs directly to the container output.
ENV PYTHONUNBUFFERED=1

# Prevent pip from retaining installation caches.
ENV PIP_NO_CACHE_DIR=1

# Set the application working directory.
WORKDIR /app

# Install the OpenMP runtime needed by numerical libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch.
RUN python -m pip install --no-cache-dir \
    torch==2.15.0+cpu \
    --index-url https://download.pytorch.org/whl/cpu \
    --extra-index-url https://pypi.org/simple

# Copy dependency definitions and version constraints.
COPY requirements.txt constraints.txt ./

# Install backend dependencies while preserving the PyTorch constraint.
RUN python -m pip install --no-cache-dir \
    -c constraints.txt \
    -r requirements.txt

# Create a non-root application user.
RUN groupadd --system app \
    && useradd --system --gid app --create-home app

# Copy application files without including ignored files.
COPY --chown=app:app . .

# Run the application as a non-root user.
USER app

# Document the API listening port.
EXPOSE 8000

# Start the FastAPI application.
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
