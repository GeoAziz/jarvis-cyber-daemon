FROM python:3.11-slim

RUN useradd --create-home --shell /bin/bash jarvis
WORKDIR /opt/app

COPY nodes/inference/requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --upgrade pip && /opt/venv/bin/pip install -r /tmp/requirements.txt

COPY nodes/inference/src /opt/app/src
RUN chown -R jarvis:jarvis /opt/app

USER jarvis
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONPATH=/opt/app/src
EXPOSE 9100
EXPOSE 9101

CMD ["python", "-u", "src/main.py"]
