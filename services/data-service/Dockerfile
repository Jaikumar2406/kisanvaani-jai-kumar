FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/libs/common

WORKDIR /app

COPY services/data-service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Shared contracts (common.models) are imported by tools.
COPY libs/common/common ./libs/common/common
COPY services/data-service/app ./app
COPY services/data-service/sql ./sql

EXPOSE 8082

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8082"]
