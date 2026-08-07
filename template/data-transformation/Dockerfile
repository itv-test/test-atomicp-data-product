# syntax=docker/dockerfile:1
ARG BASE_REGISTRY=europe-west2-docker.pkg.dev/itv-data-platformconfig-prd/platform-base-images
FROM ${BASE_REGISTRY}/poetry-python-3.12:latest

COPY . .
RUN \
    --mount=type=tmpfs,dst=/opt/.cache \
    --mount=type=tmpfs,dst=/root/.config/pypoetry \
    --mount=type=secret,id=ARTIFACT_REGISTRY_USERNAME,env=ARTIFACT_REGISTRY_USERNAME \
    --mount=type=secret,id=ARTIFACT_REGISTRY_PASSWORD,env=ARTIFACT_REGISTRY_PASSWORD \
    poetry config http-basic.artifact-registry $ARTIFACT_REGISTRY_USERNAME $ARTIFACT_REGISTRY_PASSWORD && \
    poetry install --only main

USER spark