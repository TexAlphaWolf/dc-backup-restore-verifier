# The bverify tool image: a small, non-root container that runs the CLI.
FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[measure]" \
    && useradd --system --no-create-home --uid 10001 bverify

# The image runs as a non-root user with no home; give matplotlib (the measure extra) a writable cache dir.
ENV MPLCONFIGDIR=/tmp/matplotlib

USER 10001
WORKDIR /work
ENTRYPOINT ["bverify"]
CMD ["--help"]
