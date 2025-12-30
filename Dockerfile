# Python runtime
FROM python:3.11-slim

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
COPY frontend/ ./frontend/

# Set environment variables
ENV PYTHONPATH=/app
ENV DD_TRACE_ENABLED=true
ENV DD_LOGS_INJECTION=true

# Expose port
EXPOSE 8000

# Run with ddtrace for automatic instrumentation
CMD ["ddtrace-run", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
