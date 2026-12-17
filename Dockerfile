FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    fortune-mod fortunes-min cowsay netcat-openbsd ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 wisecow \
    && useradd -u 10001 -g 10001 -M wisecow \
    && mkdir -p /work && chown 10001:10001 /work
ENV PATH="/usr/games:${PATH}"
COPY wisecow.sh /usr/local/bin/wisecow
RUN chmod 755 /usr/local/bin/wisecow
WORKDIR /work
USER 10001:10001
EXPOSE 4499
ENTRYPOINT ["/usr/local/bin/wisecow"]
