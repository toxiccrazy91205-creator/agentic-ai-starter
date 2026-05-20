# Use official slim Python runtime as base image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=10000
ENV DATABASE_DIR=/app/data

# Create working directory
WORKDIR /app

# Install system dependencies (e.g. for build tools, network checks, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements file to leverage Docker build cache
COPY requirements.txt /app/

# Install python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . /app/

# Ensure correct execution permissions on entrypoint script
RUN chmod +x /app/entrypoint.sh

# Run static assets compilation using dummy key
ENV SECRET_KEY="build-dummy-key"
RUN python manage.py collectstatic --noinput

# Expose container port
EXPOSE 10000

# Set entrypoint script
ENTRYPOINT ["/app/entrypoint.sh"]
