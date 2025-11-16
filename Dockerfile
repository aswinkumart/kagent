FROM python:3.11-slim

WORKDIR /app

COPY cmd/kagent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY cmd/kagent/agent.py .
COPY cmd/kagent/github_mcp.py .
COPY cmd/kagent/nlp_processor.py .

EXPOSE 8081

CMD ["python", "agent.py"]