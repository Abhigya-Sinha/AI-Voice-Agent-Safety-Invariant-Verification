FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install project and pinned dependencies
COPY pyproject.toml .
COPY src ./src
COPY tests ./tests

RUN pip install --no-cache-dir --upgrade pip==24.3.1 \
    && pip install --no-cache-dir .

# Run tests and sample batch benchmark by default; override CMD to serve API
CMD ["sh", "-c", "pytest -q && python -m src.pipeline.runner"]
