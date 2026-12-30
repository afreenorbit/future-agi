# The agent on its own, for Future AGI's simulator: POST /chat {"session_id", "message"} on port 8080.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY get_ready.py run.py ./
ENV STILLHERE_HOME=/app/home HOST=0.0.0.0 PORT=8080 PYTHONUTF8=1 STILLHERE_MEMORY=in-process STILLHERE_DB=:memory:
# The user comes before the download: changing the owner of the model later would store it twice.
RUN useradd agent && mkdir -p results home && chown agent home
USER agent
# FULL=0 builds a small image that understands replies with the word list alone.
ARG FULL=1
RUN if [ "$FULL" = "1" ]; then python get_ready.py --no-trajectdb; fi
COPY stillhere stillhere
COPY data data
EXPOSE 8080
CMD ["python", "run.py"]
