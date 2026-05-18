FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY camera_agent/requirements.txt /app/camera_agent/requirements.txt
RUN pip install --no-cache-dir -r /app/camera_agent/requirements.txt

COPY camera_agent /app/camera_agent

WORKDIR /app

EXPOSE 8501

CMD ["adk", "web", "--host", "0.0.0.0", "--port", "8501", "camera_agent"]