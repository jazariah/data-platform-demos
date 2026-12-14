#!/usr/bin/env bash
# siem-soc HBase entrypoint.
#
# Starts:
#   * Thrift server (background)  — port 9090 API, 9095 UI
#   * HBase master (foreground)   — brings up embedded ZooKeeper (2181)
#                                    and RegionServer (16010 UI, 16020)
#
# Standalone mode: master + region + ZK live in one JVM. The Thrift
# server is a second JVM the happybase clients talk to.
#
# We keep master in the foreground so `docker stop` / compose health
# checks track its lifecycle. If the master dies, the container exits.

set -e

# Bind-mounted from ../data/hbase on the host (see docker-compose.yml).
# Ensure the sub-dirs referenced from hbase-site.xml exist and are writable.
mkdir -p /hbase-data/zk /hbase-data/tmp /hbase-data/logs
export HBASE_LOG_DIR=/hbase-data/logs

# Thrift API on 9090, Thrift web UI on 9095.
# Runs in the background — its log goes to /hbase-data/logs.
hbase thrift start >/hbase-data/logs/hbase-thrift.out 2>&1 &

# Master in the foreground.  Also spawns the region server and the
# embedded ZooKeeper because hbase.cluster.distributed=false.
exec hbase master start
