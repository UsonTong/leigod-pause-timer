FROM python:3-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY leigod_timer /app/leigod_timer
COPY main.py /app/main.py
COPY scheduler.py /app/scheduler.py
COPY config/config.ini /app/config/config.ini

ENV PYTHONUNBUFFERED=1

CMD ["python", "/app/scheduler.py"]
