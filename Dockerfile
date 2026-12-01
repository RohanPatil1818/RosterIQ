FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements.lock.txt* ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home rosteriq && chown -R rosteriq:rosteriq /app
USER rosteriq
EXPOSE 8000
CMD ["python", "-m", "scripts.start"]
