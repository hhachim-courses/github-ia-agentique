# Écrit pour cette formation. L'image officielle du runner est presque nue. On y ajoute ce que
# ubuntu-latest fournit et que les ateliers utilisent (gh, Node.js, make, pipx), plus Copilot CLI.
FROM node:24-bookworm-slim AS node

FROM ghcr.io/actions/actions-runner:2.339.1
USER root
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl zip make pipx \
 && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
      -o /usr/share/keyrings/githubcli.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli.gpg] https://cli.github.com/packages stable main" \
      > /etc/apt/sources.list.d/github-cli.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends gh \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g @github/copilot@1.0.128 \
 && chown -R runner:runner /usr/local/lib/node_modules /usr/local/bin
# L'image officielle recopie tout son journal interne à l'écran : illisible pour un élève.
ENV ACTIONS_RUNNER_PRINT_LOG_TO_STDOUT=
USER runner
