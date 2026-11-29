# syntax=docker/dockerfile:1
#
# Example custom container. Build and push, then reference it by its full name
# in the module:
#   docker build -t quay.io/erdikilic/example:0.1.0 containers/example
#   docker push  quay.io/erdikilic/example:0.1.0
#   # in modules/local/<tool>/main.nf:  container 'quay.io/erdikilic/example:0.1.0'
#
# The base image is pinned by tag and digest. Each tool pin sits on its own line
# under a `# renovate:` comment naming its source, which Renovate reads to keep
# the version current: `datasource=conda depName=<channel>/<name>` above a
# `<channel>::<name>=<version>` item, `datasource=pypi depName=<name>` above a
# `<name>==<version>` item of a pip install.
FROM mambaorg/micromamba:2.10.0@sha256:e1476182cd40eb1f7c0cfae4adec9bfd78f3d7f05c61368306abfdc8939c1198

LABEL org.opencontainers.image.source="https://github.com/erdikilic/nextflow-template" \
      org.opencontainers.image.licenses="Apache-2.0"

USER 0
RUN apt-get update && apt-get install -y --no-install-recommends procps \
    && rm -rf /var/lib/apt/lists/*
# 57439 is MAMBA_USER_ID / MAMBA_USER_GID (mambauser) in the micromamba base image.
USER 57439:57439

RUN micromamba install --yes --name base \
        # renovate: datasource=conda depName=conda-forge/python
        conda-forge::python=3.14.10 \
        # renovate: datasource=conda depName=conda-forge/pandas
        conda-forge::pandas=3.1.1 \
    && micromamba clean --all --yes
