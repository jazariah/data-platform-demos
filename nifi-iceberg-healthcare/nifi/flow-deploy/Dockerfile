FROM python:3.12-slim

RUN pip install --no-cache-dir httpx==0.28.1

# deploy_flow.py mounted at runtime from ../scripts/deploy_flow.py
CMD ["python", "/deploy_flow.py"]
