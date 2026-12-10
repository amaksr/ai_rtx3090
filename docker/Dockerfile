# The sandbox for the agent and the acceptance tests.
#
# The runner starts one container per OpenCode stage, with only the model's
# project mounted at /workspace, so the agent cannot see the repo or the tests.
# The tests run in another container of the same image, with the project and
# stories/tests mounted.
#
# Build from the repo root:
#   docker build -t sdd-rtx3090 -f docker/Dockerfile .

FROM python:3.13-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    UV_TOOL_DIR=/opt/uv-tools \
    UV_TOOL_BIN_DIR=/usr/local/bin

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl ca-certificates xz-utils libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Node.js 24, the version the runs on Windows used.
ARG NODE_VERSION=24.15.0
RUN curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
    | tar -xJ -C /usr/local --strip-components=1 \
    && node --version

ARG OPENCODE_VERSION=2.2.7
RUN npm install -g "@opencode/cli@${OPENCODE_VERSION}" && npm cache clean --force

ARG UV_VERSION=0.11.19
ARG SPECKIT_VERSION=0.12.14
RUN pip install "uv==${UV_VERSION}" \
    && uv tool install "specify-cli @ git+https://github.com/github/spec-kit.git@v${SPECKIT_VERSION}"

# The project's packages: the agent runs its code and tests with them, and the
# acceptance tests use the same ones.
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt \
    && python -m playwright install --with-deps chromium \
    && chmod -R a+rX /opt/ms-playwright

# The container runs as the host user, so the project's files stay the host
# user's; git must accept a repo owned by another uid.
RUN git config --system safe.directory '*' \
    && git config --system user.name sdd-agent \
    && git config --system user.email sdd-agent@localhost \
    && mkdir -p /home/agent && chmod 1777 /home/agent

ENV HOME=/home/agent
WORKDIR /workspace
