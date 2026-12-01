FROM python:3.12-alpine
RUN apk add --no-cache postgresql-client
WORKDIR /work
COPY contracts/database /work/contracts/database
COPY deploy/verify_registry_volume.py /work/verify_registry_volume.py
CMD ["python", "contracts/database/migrate.py", "up"]
