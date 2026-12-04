FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /app
COPY src/ ./src/
COPY run_task.py .
# build 审计：无 COPY 答案/数据文件，无 curl/wget 外部资源
CMD ["python", "run_task.py"]
