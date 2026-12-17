FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 PORT=7860 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY backend/requirements-lock.txt /app/backend/requirements-lock.txt
RUN pip install --no-cache-dir -r backend/requirements-lock.txt
COPY backend/ /app/backend/
COPY data/ /app/data/
COPY dist/ /app/dist/
COPY app.py /app/app.py
# Startup audit rewrites this derived report; other application files stay root-owned.
RUN chown 10001:10001 /app/data/completeness-report.json
USER 10001:10001
EXPOSE 7860
CMD ["python", "-u", "app.py"]
