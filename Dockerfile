FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY spider/ spider/
COPY scripts/ scripts/
COPY data/ data/
COPY server.py .
COPY web/ web/
EXPOSE 8765
CMD ["python", "server.py"]
