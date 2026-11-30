FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DATA_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core fontconfig curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Poppins for graphics and captions (add more Google Fonts here if your style profiles use them)
RUN mkdir -p /usr/share/fonts/truetype/poppins && cd /usr/share/fonts/truetype/poppins \
    && for w in Regular Medium SemiBold Bold; do \
         curl -fsSLo Poppins-$w.ttf https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-$w.ttf; done \
    && fc-cache -f

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt && playwright install --with-deps chromium

COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
