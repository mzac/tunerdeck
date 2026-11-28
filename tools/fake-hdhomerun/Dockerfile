FROM python:3.15-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir fastapi==0.165.0 "uvicorn[standard]==0.54.0"
WORKDIR /app
COPY fake_hdhomerun.py .
ENV FAKE_BASE_URL=http://fake-hdhomerun:5004 TUNER_COUNT=4
EXPOSE 5004
CMD ["uvicorn", "fake_hdhomerun:app", "--host", "0.0.0.0", "--port", "5004"]
