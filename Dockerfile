FROM gcc:14 AS build
COPY totals.cpp /src/
RUN g++ -O2 -std=c++17 -shared -fPIC /src/totals.cpp -o /totals.so

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng ffmpeg && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m desk && mkdir /store && chown desk /store
COPY --from=build /totals.so .
COPY due_calls.py voices.py server.py desk.js index.html greeting.json ./
ENV FEE_DATA=/store
USER desk
EXPOSE 8000
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8000"]
