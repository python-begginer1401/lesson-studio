FROM python:3.11-slim-bookworm AS standard
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    JATA_MODEL_DIR=/opt/jata TINY_MODEL_DIR=/opt/tiny STUDIO_DATA=/data \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core fonts-dejavu-core poppler-utils tesseract-ocr-ara tesseract-ocr-eng tesseract-ocr ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home -u 10001 studio && mkdir /data && chown studio /data
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY tiny_voice.py jata_voice.py ./
RUN python tiny_voice.py --install --smoke-test /tmp/samples && rm -r /tmp/samples
COPY jobs.py server.py pipeline.py extract.py storage.py azure_voice.py accounts.py bridge.py ./
COPY public ./public
USER studio
EXPOSE 8080
CMD ["python","server.py"]
