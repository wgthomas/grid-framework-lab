# ============================================================
# Grid Framework Lab — Air-Gapped Docker Build
# ============================================================
# Build with:  docker build -t grid-framework-lab .
# Or offline:  docker build --network=none -t grid-framework-lab .
# ============================================================

FROM python:3.12-slim

LABEL maintainer="wgthomas"
LABEL description="Grid Framework Lab Edition — offline agent factory"

WORKDIR /app

# Copy wheels first for layer caching
COPY wheels/ /app/wheels/
COPY requirements.txt /app/

# Install from local wheels (no network needed)
RUN pip install --no-cache-dir --no-index --find-links=/app/wheels \
    -r requirements.txt 2>/dev/null || \
    pip install --no-cache-dir -r requirements.txt

# Copy framework code
COPY grid/ /app/grid/
COPY configs/ /app/configs/
COPY templates/ /app/templates/
COPY main.py /app/
COPY bake.py /app/

# Default config — override with -e GRID_CONFIG=configs/your_agent.yaml
ENV GRID_CONFIG=configs/confluence.yaml

# Gradio default port
EXPOSE 7860 7861 7862 7863 7870

CMD ["python", "main.py"]
