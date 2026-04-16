FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-built index is committed to repo — no build step needed
# To rebuild: docker run policy-search python ingest.py

EXPOSE 8000

CMD ["python", "main.py"]
