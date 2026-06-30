FROM python:3.11-slim

WORKDIR /app

COPY src /app/src

RUN pip install --no-cache-dir /app/src/langchain_client /app/src/api_agents

WORKDIR /app/src/api_agents/agents

EXPOSE 8000

CMD ["python", "main.py"]

