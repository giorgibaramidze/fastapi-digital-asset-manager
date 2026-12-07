import os

bind = "0.0.0.0:8000"
worker_class = "uvicorn_worker.UvicornWorker"

# Cap default workers so each process's DB/Mongo/Redis pools don't exhaust memory
workers = int(os.getenv("WEB_CONCURRENCY", min((os.cpu_count() or 1) * 2 + 1, 4)))

timeout = 60
graceful_timeout = 30
keepalive = 5

# Trust X-Forwarded-* headers passed by Nginx in the Docker network
forwarded_allow_ips = "*"

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")