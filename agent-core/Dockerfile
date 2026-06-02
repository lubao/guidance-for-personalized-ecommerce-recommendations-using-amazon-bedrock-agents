FROM public.ecr.aws/docker/library/python:3.12-slim

# Fail fast on architecture mismatch. AgentCore Runtime ONLY accepts arm64 images.
# A plain `docker build` on an x86 host silently produces an amd64 image whose
# error would otherwise surface only at `update-agent-runtime` time. Surface it
# here instead, in seconds, with an actionable message.
RUN arch="$(uname -m)"; \
    if [ "$arch" != "aarch64" ] && [ "$arch" != "arm64" ]; then \
        echo "ERROR: AgentCore Runtime requires an arm64 image, but this build is running on '$arch'." >&2; \
        echo "On an x86 host, set up buildx + QEMU and build for arm64, e.g.:" >&2; \
        echo "  docker run --privileged --rm tonistiigi/binfmt --install arm64" >&2; \
        echo "  docker buildx create --use" >&2; \
        echo "  docker buildx build --platform linux/arm64 -t <repo>:latest --push ." >&2; \
        exit 1; \
    fi

WORKDIR /app
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir aws-opentelemetry-distro==0.10.1

ENV AWS_DEFAULT_REGION=us-east-1

RUN useradd -m -u 1000 bedrock_agentcore
USER bedrock_agentcore

EXPOSE 8080
EXPOSE 8000

COPY . .

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/ping || exit 1

CMD ["opentelemetry-instrument", "python", "agent.py"]
