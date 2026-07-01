FROM python:3.12-slim

# gitpython shells out to the real `git` binary — without it, importing
# contextpilot.indexing.git_processor (and therefore the whole app) fails
# at startup with "Bad git executable".
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY contextpilot ./contextpilot

# Install the CPU-only torch build first — sentence-transformers otherwise
# pulls torch's default (CUDA-bundled) wheel, adding gigabytes of NVIDIA
# libraries that are useless in a container with no GPU access.
RUN pip install --no-cache-dir torch --extra-index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir .

# The repo to index/serve is mounted at runtime (see docker-compose.yml).
VOLUME ["/repo"]
ENV CONTEXTPILOT_EMBEDDING_BACKEND=local

EXPOSE 8765

ENTRYPOINT ["contextpilot"]
CMD ["serve", "--api", "--host", "0.0.0.0", "--port", "8765", "--path", "/repo"]
