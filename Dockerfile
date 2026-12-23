
FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY analyzer.py .
COPY templates ./templates
COPY static ./static
COPY test_app.py .
COPY dockerfile_generator.py .

EXPOSE 5000

CMD ["python", "app.py"]
