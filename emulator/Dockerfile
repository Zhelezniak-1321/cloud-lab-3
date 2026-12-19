FROM python:3.12.7-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY emulator.py .
RUN useradd --create-home --uid 10001 sensor
USER sensor
# TARGET_URL і API_KEY передаються через -e при запуску, в образ не вшиваються
CMD ["python", "emulator.py"]
