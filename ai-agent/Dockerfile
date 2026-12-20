FROM python:3.12-alpine

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup -S agent && adduser -S -G agent agent \
    && mkdir -p /var/log/ai-agent && chown -R agent:agent /var/log/ai-agent

COPY --chown=agent:agent app ./app

ENV PYTHONUNBUFFERED=1 \
    AUDIT_LOG_PATH=/var/log/ai-agent/audit.jsonl

USER agent

EXPOSE 8090

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]
