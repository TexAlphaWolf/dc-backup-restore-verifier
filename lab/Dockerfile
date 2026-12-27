# A throwaway host for the disaster-recovery drill: seed app data (incl. a SQLite DB), back it up with bverify,
# prove the backup by restoring and verifying it, then show a corrupted blob being caught. Self-contained.
FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY lab/seed.py /lab/seed.py
COPY lab/run_lab.sh /usr/local/bin/run_lab.sh
RUN chmod +x /usr/local/bin/run_lab.sh

WORKDIR /work
CMD ["/usr/local/bin/run_lab.sh"]
