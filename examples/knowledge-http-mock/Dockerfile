FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.*" "uvicorn==0.32.*"
COPY app.py .
ENV KNOWLEDGE_MOCK_FILE=/data/data.json
VOLUME /data
EXPOSE 8088
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8088"]
