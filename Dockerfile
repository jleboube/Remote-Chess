FROM python:3.12-alpine

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app.py .
COPY static ./static
COPY templates ./templates

EXPOSE 5000

# Run with gunicorn
CMD ["gunicorn", "app:app", "-w", "1", "-k", "sync", "-b", "0.0.0.0:5000", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-"]
