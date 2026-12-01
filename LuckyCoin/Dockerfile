FROM dimasmaualana/eth:latest

COPY deploy/ /home/ctf/

COPY contracts /tmp/contracts

# Pre-install solc 0.8.28 so forge doesn't need to fetch the version list at build time
RUN SOLC_VERSION="0.8.28" \
    && mkdir -p /root/.svm/${SOLC_VERSION} \
    && curl -fsSL "https://github.com/ethereum/solidity/releases/download/v${SOLC_VERSION}/solc-static-linux" \
       -o /root/.svm/${SOLC_VERSION}/solc-${SOLC_VERSION} \
    && chmod +x /root/.svm/${SOLC_VERSION}/solc-${SOLC_VERSION} \
    && echo "${SOLC_VERSION}" > /root/.svm/.global_version

RUN true \
    && cd /home/ctf \
    && pip install -r requirements.txt --break-system-packages \
    && cd /tmp/contracts \
    && forge build --out /home/ctf/compiled \
    && rm -rf /tmp/contracts \
    && true
