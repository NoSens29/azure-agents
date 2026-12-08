FROM python:3.12-slim

# Logs sin buffer, para ver las respuestas al instante
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent_chat.py .

# Correr como usuario sin privilegios
RUN useradd --create-home appuser
USER appuser

ENTRYPOINT ["python", "agent_chat.py"]
