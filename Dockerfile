FROM python:3.11-slim-bullseye
WORKDIR /usr/local/app
COPY requirements.txt .
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
RUN echo 'Installation Complete'
ENTRYPOINT [ "bash" ]
# CMD ["python", "main.py"]