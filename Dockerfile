# 1. Base image: official lightweight Python 3.11 image
FROM python:3.11-slim

# 2. Working directory inside the container
WORKDIR /app

# Keep Python output unbuffered and skip .pyc files in the container
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. Copy dependency list first for better Docker layer caching, then install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Copy application source code
COPY src ./src

# Document the port FastAPI listens on
EXPOSE 8000

# 5. Start Uvicorn bound to 0.0.0.0 so host port mapping (-p 8000:8000) works
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
