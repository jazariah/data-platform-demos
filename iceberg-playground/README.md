# Apache Iceberg local playground (Docker)

A small, self-contained stack for learning **Apache Iceberg** with **Apache Spark 3.x**, **MinIO** (S3-compatible storage), and **Jupyter**. Everything runs on your laptop with **Docker Compose** — no Kubernetes and no separate Hive Metastore.

## Architecture

```mermaid
flowchart LR
  subgraph browser [Your laptop browser]
    J[ Jupyter Lab ]
    MUI[ MinIO Console ]
  end

  subgraph docker [Docker Compose network]
    NB[ Jupyter + Spark driver local star mode ]
    S3[ MinIO S3 API ]
  end

  J -->|"http://localhost:8888"| NB
  MUI -->|"http://localhost:9001"| S3

  NB -->|"S3A + keys from spark.hadoop.fs.s3a.*"| S3
  NB -.->|"Iceberg Hadoop catalog warehouse: s3a://iceberg-warehouse/warehouse"| S3
```

Spark runs **inside the Jupyter container** in local mode (`local[*]`). **Iceberg is not a separate container**: it is a **library plus Spark extensions** resolved from Maven (`spark.jars.packages`). The **Hadoop Iceberg catalog** stores table metadata JSON and pointers to manifest files **in the same MinIO bucket** prefix as your data warehouse path. Jupyter notebooks issue **Spark SQL**; Spark writes **Parquet (or other formats)** and Iceberg **metadata** to MinIO via the **S3A** filesystem.

## What you get

| Piece | Role |
|--------|------|
| **MinIO** | S3-compatible object store; holds Iceberg **data files** and **metadata** (`s3a://iceberg-warehouse/...`). |
| **Jupyter + PySpark** | Interactive notebooks; Spark runs in **local** mode inside the container. |
| **Apache Iceberg** | Loaded as Spark **extensions** + **runtime JARs** (not a separate long-running “Iceberg server”). |
| **Hadoop catalog** | Iceberg catalog type configured in Spark; warehouse path lives entirely under MinIO. |

## Versions (tested combo)

| Component | Version / image |
|-----------|----------------|
| Spark (in `jupyter/pyspark-notebook`) | **3.5.0**, Scala **2.12** |
| Apache Iceberg | **1.5.2** (`iceberg-spark-runtime-3.5_2.12`), via `spark.jars.packages` |
| Hadoop S3A + AWS SDK | **3.3.4** / **1.12.367** (for MinIO connectivity) |
| MinIO server | pinned **RELEASE** tag in `docker-compose.yml` |
| MinIO Client (`mc`) | `latest` (see comment in compose; pin by digest if you need strict reproducibility) |

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) with **Compose V2** (Docker Desktop includes it).
- **Compose 2.20+** recommended so `minio-init` can use `condition: service_completed_successfully`. If your Compose is older, remove that condition under `jupyter.depends_on.minio-init` and rely on a short delay or re-run `docker compose up` once MinIO is ready.

## Quick start

1. **Clone or copy this folder** to your machine.

2. **Start the stack** (builds the Jupyter image the first time):

   ```bash
   ./scripts/start.sh
   ```

   Or:

   ```bash
   docker compose up --build
   ```

3. **Copy the Jupyter URL with token** from the logs, e.g.:

   ```text
   http://127.0.0.1:8888/lab?token=...
   ```

   Open it in a browser.

4. **(Optional) Regenerate synthetic claims CSV** on the host or in the container:

   ```bash
   docker compose exec jupyter python /home/jovyan/work/scripts/generate_claims.py --rows 5000
   ```

5. Open the sample notebook:

   `notebooks/01_iceberg_insurance_playground.ipynb`

The first Spark job downloads Maven JARs listed in `conf/spark-defaults.conf` (Iceberg + Hadoop S3A). That can take **1–2 minutes** the first time; later runs are faster.

## Services & ports

| Service | Port | Notes |
|---------|------|--------|
| Jupyter | `8888` | Lab / Notebook UI |
| MinIO S3 API | `9000` | Used by Spark (`s3a://`) |
| MinIO Console | `9001` | Web UI (`minioadmin` / `minioadmin` by default) |

## Project layout

```text
.
├── docker-compose.yml      # MinIO + init + Jupyter
├── Dockerfile              # Jupyter + Spark conf + pip deps
├── requirements.txt        # pandas, Faker, matplotlib
├── conf/
│   └── spark-defaults.conf # Iceberg catalog, S3A/MinIO, spark.jars.packages
├── notebooks/
│   └── 01_iceberg_insurance_playground.ipynb
├── scripts/
│   ├── generate_claims.py  # Synthetic insurance claims CSV
│   ├── minio-init.sh       # Creates iceberg-warehouse bucket
│   ├── start.sh            # docker compose up --build
│   └── stop.sh             # docker compose down
├── sql/
│   └── sample_queries.sql  # Copy/paste Spark SQL examples
└── data/                   # claims.csv appears here after generation
```

## Synthetic dataset

`scripts/generate_claims.py` produces **CSV** with:

- `claim_id`, `policy_id`, `claimant_name`, `claim_amount`, `claim_type`, `state`, `provider_name`, `fraud_score`, `claim_date`

The notebook will call this script automatically if `data/claims.csv` is missing.

## Learning path inside the notebook

1. **Create** an Iceberg table (`format-version=2`) backed by MinIO.
2. **Load** CSV into Iceberg (`createOrReplace`).
3. **`INSERT`** sample rows.
4. **`UPDATE`** rows matching a rule (e.g. high-value theft in FL).
5. **`DELETE`** demo rows.
6. **`MERGE`** to update `fraud_score` for two existing `claim_id` values.
7. **Snapshots / time travel** — inspect `metadata_log` / `snapshots` and `VERSION AS OF`.
8. **Analytics** — suspicious claims, aggregates by state, provider risk, monthly trends.

Additional standalone SQL examples live in `sql/sample_queries.sql`.

## Configuration notes (educational)

- **`spark.sql.catalog.iceberg.*`**: defines a Spark **named catalog** called `iceberg` using Iceberg’s **`hadoop`** catalog type. The **warehouse** URI is the root under which Iceberg creates namespaces and tables.
- **`spark.hadoop.fs.s3a.*`**: points Hadoop’s **S3A** filesystem at **MinIO** (`path.style.access=true` is required for MinIO-style endpoints).
- **`spark.jars.packages`**: lets Spark download **Iceberg Spark runtime** and **AWS SDK / Hadoop AWS** JARs at runtime. This keeps the Docker image smaller at the cost of a first-run download.

## Stopping and cleaning

```bash
docker compose down
```

Remove MinIO volume (deletes warehouse data):

```bash
docker compose down -v
```

## Troubleshooting

- **`ModuleNotFoundError: pyspark` in a custom image** — this stack sets `PYTHONPATH` in the `Dockerfile` so `import pyspark` works in Jupyter kernels. If you change the base image, confirm `${SPARK_HOME}/python` and the `py4j-*-src.zip` path still match.
- **Jupyter cannot reach MinIO** — ensure you use the **Docker network** hostname `http://minio:9000` inside containers (already set in `spark-defaults.conf`). From your Mac browser, use `localhost:9001` for the MinIO console only.
- **`service_completed_successfully` unsupported** — upgrade Docker Compose or simplify `depends_on` as noted above.
- **SSL / endpoint errors** — confirm `fs.s3a.path.style.access=true` and `fs.s3a.connection.ssl.enabled=false` for plain HTTP MinIO.

## License

Educational template — use and modify freely.

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
