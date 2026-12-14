# siem-soc — local HBase image
#
# Standalone Apache HBase 2.5.11 on a multi-arch JRE base image.
# Runs native on Apple Silicon (arm64) and x86_64 alike — no Rosetta.
# Embedded ZooKeeper + Thrift server (port 9090) so happybase clients
# (agent/tools.py, hbase/seed_hbase.py) work unchanged.
#
# Build:  docker compose -f compose/docker-compose.yml build hbase
# Called automatically by scripts/up.sh via the compose `build:` block.

FROM eclipse-temurin:11-jre-jammy

ARG HBASE_VERSION=2.5.11
ARG HBASE_TARBALL=hbase-${HBASE_VERSION}-bin.tar.gz
ARG HBASE_URL=https://archive.apache.org/dist/hbase/${HBASE_VERSION}/${HBASE_TARBALL}
# From https://archive.apache.org/dist/hbase/2.5.11/hbase-2.5.11-bin.tar.gz.sha512
ARG HBASE_SHA512=bad94b693c2f3013f91fb50bf8678d48c749815a8ca335531e85c0b62bfc18d34df253a43b50aa66b7ed5c1ff379e8ea0213b4a6f21441f93dd83eb21dec473c

ENV HBASE_HOME=/opt/hbase
ENV PATH=${HBASE_HOME}/bin:${PATH}
# HBase 2.5 shell scripts still probe JAVA_HOME even when java is on PATH.
ENV JAVA_HOME=/opt/java/openjdk

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        curl bash procps ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && curl -fsSL -o /tmp/${HBASE_TARBALL} ${HBASE_URL} \
 && echo "${HBASE_SHA512}  /tmp/${HBASE_TARBALL}" | sha512sum -c - \
 && mkdir -p ${HBASE_HOME} \
 && tar -xzf /tmp/${HBASE_TARBALL} -C ${HBASE_HOME} --strip-components=1 \
 && rm -f /tmp/${HBASE_TARBALL}

COPY hbase-site.xml ${HBASE_HOME}/conf/hbase-site.xml
COPY entrypoint.sh /usr/local/bin/hbase-entrypoint
RUN chmod +x /usr/local/bin/hbase-entrypoint

# Master UI, RegionServer info, ZK, Thrift API, Thrift UI
EXPOSE 16010 16020 2181 9090 9095

CMD ["/usr/local/bin/hbase-entrypoint"]
